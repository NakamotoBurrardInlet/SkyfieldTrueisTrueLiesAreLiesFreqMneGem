from __future__ import annotations

import argparse
import asyncio
import json
import logging
import math
import os
import signal as os_signal
import time
import zlib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Optional, Tuple

import mne
import numpy as np
from scipy import signal
from skyfield.api import load

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 50505
DEFAULT_MODEL = "gemini-3.8-flash"
SCHEMA_VERSION = 2

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("telemetry")


@dataclass(frozen=True)
class SignalMetrics:
    peak_freq_hz: float
    peak_psd_db: float
    snr_db: float
    rms_amplitude: float
    spectral_entropy: float


@dataclass(frozen=True)
class EphemerisState:
    mars_xyz_km: Tuple[float, float, float]
    distance_km: float
    radial_velocity_kms: float
    light_time_sec: float


@dataclass(frozen=True)
class TelemetryPacket:
    schema_version: int
    sequence: int
    utc_timestamp: str
    signal: SignalMetrics
    ephemeris: EphemerisState
    all_values_finite: bool
    ai_summary: Optional[str] = None

    def encode_with_crc(self) -> bytes:
        body = json.dumps(asdict(self), allow_nan=False, separators=(",", ":")).encode("utf-8")
        crc = zlib.crc32(body) & 0xFFFFFFFF
        envelope = {"crc32": f"{crc:08x}", "payload": asdict(self)}
        return json.dumps(envelope, allow_nan=False, separators=(",", ":")).encode("utf-8")

    @staticmethod
    def verify_and_decode(raw_bytes: bytes) -> Tuple[dict[str, Any], bool]:
        envelope = json.loads(raw_bytes.decode("utf-8"))
        payload = envelope["payload"]
        expected_crc = envelope["crc32"]
        canonical = json.dumps(payload, allow_nan=False, separators=(",", ":")).encode("utf-8")
        actual_crc = f"{zlib.crc32(canonical) & 0xFFFFFFFF:08x}"
        return payload, (actual_crc == expected_crc)


def sanitize_float(value: float, fallback: float = 0.0) -> Tuple[float, bool]:
    if isinstance(value, (int, float, np.floating)) and math.isfinite(float(value)):
        return float(value), True
    return float(fallback), False


def compute_signal_metrics(
    sample_rate_hz: float,
    freq_hz: float,
    duration_sec: float = 2.0,
    noise_std: float = 0.05,
    nperseg: int = 1024,
    nfft: int = 2048,
    rng: Optional[np.random.Generator] = None,
) -> Tuple[SignalMetrics, bool]:
    """Generates a noisy sine wave, processes via MNE RawArray + Welch PSD, and extracts metrics."""
    if sample_rate_hz <= 0 or not math.isfinite(sample_rate_hz):
        raise ValueError("sample_rate_hz must be a positive finite number.")
    if duration_sec <= 0 or not math.isfinite(duration_sec):
        raise ValueError("duration_sec must be a positive finite number.")

    generator = rng or np.random.default_rng()
    n_samples = max(1, int(round(duration_sec * sample_rate_hz)))
    t = np.arange(n_samples, dtype=np.float64) / float(sample_rate_hz)
    wave = np.sin(2.0 * np.pi * float(freq_hz) * t)
    if noise_std > 0:
        wave = wave + generator.normal(0.0, noise_std, size=n_samples)

    wave = np.nan_to_num(wave, nan=0.0, posinf=0.0, neginf=0.0)
    info = mne.create_info(ch_names=["SYN_01"], sfreq=float(sample_rate_hz), ch_types=["misc"])
    raw = mne.io.RawArray(wave[np.newaxis, :], info, verbose=False)
    samples = raw.get_data()[0]

    rms = float(np.sqrt(np.mean(samples ** 2)))
    effective_nperseg = min(int(nperseg), len(samples))
    effective_nfft = max(effective_nperseg, int(nfft))
    freqs, psd = signal.welch(
        samples,
        fs=float(sample_rate_hz),
        window="hann",
        nperseg=effective_nperseg,
        nfft=effective_nfft,
    )

    valid_mask = np.isfinite(freqs) & np.isfinite(psd) & (psd >= 0)
    if not np.any(valid_mask):
        return SignalMetrics(0.0, -120.0, 0.0, 0.0, 0.0), False

    safe_psd = np.where(valid_mask, psd, 0.0)
    peak_idx = int(np.argmax(safe_psd))
    peak_freq = float(freqs[peak_idx])
    peak_power = float(safe_psd[peak_idx])
    peak_psd_db = 10.0 * math.log10(max(peak_power, 1e-18))

    # Median PSD outside the peak bin acts as a robust noise-floor estimate
    noise_mask = valid_mask.copy()
    noise_mask[max(0, peak_idx - 2) : peak_idx + 3] = False
    noise_floor = float(np.median(safe_psd[noise_mask])) if np.any(noise_mask) else 1e-18
    snr_db = 10.0 * math.log10(max(peak_power, 1e-18) / max(noise_floor, 1e-18))

    # Normalized spectral entropy (0 = pure tone, 1 = white noise)
    psd_sum = float(np.sum(safe_psd))
    if psd_sum > 0:
        p = safe_psd / psd_sum
        p_nonzero = p[p > 0]
        entropy = float(-np.sum(p_nonzero * np.log2(p_nonzero)) / math.log2(max(len(safe_psd), 2)))
    else:
        entropy = 0.0

    checks = [
        sanitize_float(peak_freq),
        sanitize_float(peak_psd_db),
        sanitize_float(snr_db),
        sanitize_float(rms),
        sanitize_float(entropy),
    ]
    all_ok = all(ok for _, ok in checks)
    return SignalMetrics(*(val for val, _ in checks)), all_ok


def compute_ephemeris_state(ts: Any, earth: Any, mars: Any) -> Tuple[EphemerisState, str, bool]:
    now = ts.now()
    astrometric = earth.at(now).observe(mars)
    pos_km = astrometric.position.km
    vel_kms = astrometric.velocity.km_per_s

    x, x_ok = sanitize_float(pos_km[0])
    y, y_ok = sanitize_float(pos_km[1])
    z, z_ok = sanitize_float(pos_km[2])
    vx, vx_ok = sanitize_float(vel_kms[0])
    vy, vy_ok = sanitize_float(vel_kms[1])
    vz, vz_ok = sanitize_float(vel_kms[2])

    dist_km = math.sqrt(x * x + y * y + z * z)
    radial_vel = (x * vx + y * vy + z * vz) / dist_km if dist_km > 0 else 0.0
    light_time_sec, lt_ok = sanitize_float(astrometric.light_time * 86400.0)

    utc_str = now.utc_strftime("%Y-%m-%d %H:%M:%S.%f")[:-3] + " UTC"
    all_ok = x_ok and y_ok and z_ok and vx_ok and vy_ok and vz_ok and lt_ok
    return (
        EphemerisState(
            mars_xyz_km=(x, y, z),
            distance_km=dist_km,
            radial_velocity_kms=radial_vel,
            light_time_sec=light_time_sec,
        ),
        utc_str,
        all_ok,
    )


def build_genai_client(use_ai: bool) -> Optional[object]:
    if not use_ai:
        return None
    if genai is None:
        logger.warning("google-genai is not installed; AI summaries disabled.")
        return None
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        logger.warning("GEMINI_API_KEY is not set; AI summaries disabled.")
        return None
    return genai.Client(api_key=api_key)


def _sync_genai_call(client: object, model_name: str, packet: TelemetryPacket) -> Optional[str]:
    if types is None:
        return None
    e = packet.ephemeris
    s = packet.signal
    prompt = (
        f"Provide one concise technical telemetry log sentence:\n"
        f"Seq #{packet.sequence} ({packet.utc_timestamp}) | "
        f"Peak={s.peak_freq_hz:.2f}Hz SNR={s.snr_db:.1f}dB Entropy={s.spectral_entropy:.3f} | "
        f"Mars dist={e.distance_km:,.1f}km v_r={e.radial_velocity_kms:+.3f}km/s "
        f"LT={e.light_time_sec:.2f}s | finite={packet.all_values_finite}"
    )
    try:
        response = client.models.generate_content(  # type: ignore[attr-defined]
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.2, max_output_tokens=100),
        )
        text = getattr(response, "text", None)
        return text.strip() if isinstance(text, str) and text.strip() else None
    except Exception as exc:
        return f"[genai error: {exc}]"


class TelemetryEmitterProtocol(asyncio.DatagramProtocol):
    def __init__(self) -> None:
        self.transport: Optional[asyncio.DatagramTransport] = None

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        self.transport = transport  # type: ignore[assignment]

    def error_received(self, exc: Exception) -> None:
        if isinstance(exc, ConnectionRefusedError):
            return
        logger.error("UDP socket error: %s", exc)


class TelemetryReceiverProtocol(asyncio.DatagramProtocol):
    def __init__(self, log_path: Optional[Path] = None) -> None:
        self.expected_seq: Optional[int] = None
        self.dropped_count = 0
        self.corrupt_count = 0
        self.log_path = log_path

    def datagram_received(self, data: bytes, addr: Tuple[str, int]) -> None:
        try:
            payload, crc_ok = TelemetryPacket.verify_and_decode(data)
        except Exception as exc:
            self.corrupt_count += 1
            logger.warning("Malformed packet from %s:%d (%s)", addr[0], addr[1], exc)
            return

        if not crc_ok:
            self.corrupt_count += 1
            logger.warning("CRC mismatch from %s:%d (total corrupt=%d)", addr[0], addr[1], self.corrupt_count)
            return

        seq = int(payload.get("sequence", -1))
        if self.expected_seq is not None and seq > self.expected_seq:
            gap = seq - self.expected_seq
            self.dropped_count += gap
            logger.warning("Detected %d dropped packet(s) before seq #%d", gap, seq)
        self.expected_seq = seq + 1

        sig = payload["signal"]
        eph = payload["ephemeris"]
        logger.info(
            "RX #%04d [%s:%d] | peak=%.2fHz SNR=%.1fdB H=%.3f | dist=%.1fkm v_r=%+.3fkm/s | dropped=%d",
            seq,
            addr[0],
            addr[1],
            sig["peak_freq_hz"],
            sig["snr_db"],
            sig["spectral_entropy"],
            eph["distance_km"],
            eph["radial_velocity_kms"],
            self.dropped_count,
        )
        if payload.get("ai_summary"):
            logger.info("   AI: %s", payload["ai_summary"])

        if self.log_path is not None:
            with self.log_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(payload, allow_nan=False) + "\n")


async def ai_worker(
    queue: asyncio.Queue[TelemetryPacket],
    client: object,
    model_name: str,
    latest_summary: dict[str, Optional[str]],
    stop_event: asyncio.Event,
) -> None:
    while not stop_event.is_set():
        try:
            packet = await asyncio.wait_for(queue.get(), timeout=0.5)
        except asyncio.TimeoutError:
            continue
        summary = await asyncio.to_thread(_sync_genai_call, client, model_name, packet)
        latest_summary["text"] = summary
        queue.task_done()


async def run_emitter_async(args: argparse.Namespace) -> None:
    loop = asyncio.get_running_loop()
    stop_event = asyncio.Event()
    for sig_name in ("SIGINT", "SIGTERM"):
        if hasattr(os_signal, sig_name):
            try:
                loop.add_signal_handler(getattr(os_signal, sig_name), stop_event.set)
            except NotImplementedError:
                pass  # Windows fallback uses KeyboardInterrupt

    ts = load.timescale()
    eph = load("de421.bsp")
    earth, mars = eph["earth"], eph["mars"]
    rng = np.random.default_rng(args.seed)

    ai_client = build_genai_client(use_ai=args.use_ai)
    ai_queue: asyncio.Queue[TelemetryPacket] = asyncio.Queue(maxsize=1)
    latest_summary: dict[str, Optional[str]] = {"text": None}
    ai_task: Optional[asyncio.Task[None]] = None
    if ai_client is not None:
        ai_task = asyncio.create_task(
            ai_worker(ai_queue, ai_client, args.model, latest_summary, stop_event)
        )

    # Unconnected UDP socket avoids [Errno 111] Connection refused when no receiver is running
    transport, _ = await loop.create_datagram_endpoint(
        TelemetryEmitterProtocol,
        local_addr=("0.0.0.0", 0),
    )
    target_addr = (args.host, int(args.port))
    log_path = Path(args.log_file) if args.log_file else None
    logger.info("Emitting schema v%d -> %s:%d (interval=%.2fs)", SCHEMA_VERSION, args.host, args.port, args.interval)

    next_tick = time.monotonic()
    seq = 0
    try:
        while not stop_event.is_set():
            if args.max_iterations is not None and seq >= args.max_iterations:
                break

            eph_state, utc_str, eph_ok = await asyncio.to_thread(
                compute_ephemeris_state, ts, earth, mars
            )
            sig_metrics, sig_ok = await asyncio.to_thread(
                compute_signal_metrics,
                args.fs,
                args.freq,
                2.0,
                args.noise_std,
                1024,
                2048,
                rng,
            )

            packet = TelemetryPacket(
                schema_version=SCHEMA_VERSION,
                sequence=seq + 1,
                utc_timestamp=utc_str,
                signal=sig_metrics,
                ephemeris=eph_state,
                all_values_finite=eph_ok and sig_ok,
                ai_summary=latest_summary["text"],
            )

            raw_bytes = packet.encode_with_crc()
            transport.sendto(raw_bytes, target_addr)

            if log_path is not None:
                with log_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(asdict(packet), allow_nan=False) + "\n")

            logger.info(
                "TX #%04d | peak=%.2fHz SNR=%.1fdB H=%.3f | dist=%.1fkm LT=%.2fs v_r=%+.3fkm/s | %dB",
                packet.sequence,
                sig_metrics.peak_freq_hz,
                sig_metrics.snr_db,
                sig_metrics.spectral_entropy,
                eph_state.distance_km,
                eph_state.light_time_sec,
                eph_state.radial_velocity_kms,
                len(raw_bytes),
            )
            if packet.ai_summary:
                logger.info("   AI (cached): %s", packet.ai_summary)

            if ai_client is not None and not ai_queue.full():
                ai_queue.put_nowait(packet)

            seq += 1
            next_tick += args.interval
            sleep_for = next_tick - time.monotonic()
            if sleep_for > 0:
                await asyncio.sleep(sleep_for)
            else:
                next_tick = time.monotonic()
    finally:
        stop_event.set()
        if ai_task is not None:
            ai_task.cancel()
            await asyncio.gather(ai_task, return_exceptions=True)
        close_fn = getattr(ai_client, "close", None)
        if callable(close_fn):
            close_fn()
        transport.close()
        logger.info("Emitter stopped cleanly after %d packet(s).", seq)


async def run_receiver_async(args: argparse.Namespace) -> None:
    loop = asyncio.get_running_loop()
    stop_event = asyncio.Event()
    for sig_name in ("SIGINT", "SIGTERM"):
        if hasattr(os_signal, sig_name):
            try:
                loop.add_signal_handler(getattr(os_signal, sig_name), stop_event.set)
            except NotImplementedError:
                pass

    log_path = Path(args.log_file) if args.log_file else None
    transport, _ = await loop.create_datagram_endpoint(
        lambda: TelemetryReceiverProtocol(log_path=log_path),
        local_addr=(args.host, int(args.port)),
    )
    logger.info("Listening on %s:%d (Ctrl+C to stop)", args.host, args.port)
    try:
        await stop_event.wait()
    finally:
        transport.close()
        logger.info("Receiver stopped cleanly.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Async telemetry emitter/receiver with DSP, ephemeris, CRC, and GenAI.")
    parser.add_argument("--listen", action="store_true", help="Run as UDP receiver.")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--fs", type=float, default=250.0, help="Sample rate in Hz.")
    parser.add_argument("--freq", type=float, default=12.0, help="Signal frequency in Hz.")
    parser.add_argument("--noise-std", type=float, default=0.05, help="Gaussian noise std dev.")
    parser.add_argument("--seed", type=int, default=None, help="RNG seed for reproducible signals.")
    parser.add_argument("--log-file", default=None, help="Optional JSONL path to append telemetry.")
    parser.add_argument("--max-iterations", type=int, default=None)
    parser.add_argument("--use-ai", action="store_true", help="Enable non-blocking Gemini summaries.")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    coro = run_receiver_async(args) if args.listen else run_emitter_async(args)
    try:
        asyncio.run(coro)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
