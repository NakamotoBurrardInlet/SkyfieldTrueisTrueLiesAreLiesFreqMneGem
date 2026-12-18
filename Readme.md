# 🌌 Async Telemetry Engine (`telemetry.py`)

> *An asynchronous, CRC32-verified UDP telemetry emitter and receiver combining real-time DSP (MNE/SciPy), planetary ephemeris (Skyfield), and non-blocking Gemini AI summaries.*

---

## 🇬🇧 English

### Overview
`telemetry.py` is a production-grade asynchronous telemetry system designed to simulate, analyze, and transmit scientific data packets over UDP without tick drift or blocking I/O. It computes synthetic signal metrics (Peak Frequency, SNR, RMS, Spectral Entropy) alongside real-time geocentric coordinates, radial velocity, and light-time delay for Mars.

### Quick Start
```bash
# Terminal 1: Start the Receiver with JSONL logging
python telemetry.py --listen --log-file rx_log.jsonl

# Terminal 2: Start the Emitter (unconnected UDP, safe without a listener)
python telemetry.py --interval 2.0 --freq 12.0 --noise-std 0.05
```

### A Great Briefing of History
The path to this script spans centuries of human curiosity:
1. **The Skies (1609–1687):** Johannes Kepler formulated the laws of planetary motion, and Isaac Newton united heaven and earth with universal gravitation—the very foundations calculated today by Skyfield and JPL's `de421.bsp` ephemeris.
2. **The Waves (1807–1965):** Joseph Fourier proved that any complex wave can be broken down into simple sines and cosines. Over a century later, Cooley and Tukey introduced the Fast Fourier Transform (FFT), enabling real-time spectral analysis (Welch's PSD) on digital computers.
3. **The Signal (1948):** Claude Shannon birthed Information Theory, giving us the concepts of *Signal-to-Noise Ratio* and *Entropy*—the exact metrics safeguarding our telemetry today.
4. **The Network (1980):** Jon Postel and David Reed introduced UDP (User Datagram Protocol), allowing fast, fire-and-forget data streaming across the globe.
5. **The Mind (2017–Present):** The Transformer architecture ushered in modern Generative AI, allowing machines to read raw numerical telemetry and summarize it in natural human language.

### 🙏 A Big Thank You to Python
Thank you, **Python**—and thank you to Guido van Rossum and the entire open-source community. Because of Python's elegance, readability, and unmatched ecosystem (`numpy`, `scipy`, `mne`, `skyfield`, `asyncio`, and `google-genai`), a single readable file can bridge astrophysics, neuro-signal processing, networking, and artificial intelligence.

---

## 🇷🇺 Русский (Russian)

### Обзор
`telemetry.py` — это асинхронная система телеметрии на базе `asyncio` и UDP с проверкой целостности CRC32. Она объединяет цифровую обработку сигналов (MNE/SciPy), расчёт эфемерид Марса (Skyfield) и неблокирующие сводки от Gemini AI.

### Быстрый запуск
```bash
# Терминал 1: Приёмник с записью в JSONL
python telemetry.py --listen --log-file rx_log.jsonl

# Терминал 2: Передатчик
python telemetry.py --interval 2.0 --freq 12.0 --noise-std 0.05
```

### Краткий экскурс в историю
От законов Кеплера (1609) и рядов Фурье (1807) до теории информации Клода Шеннона (1948), протокола UDP (1980) и современных нейросетей — этот код объединяет четыре столетия научных открытий.

### 🙏 Огромное спасибо Python
Спасибо **Python** и его создателю Гвидо ван Россуму. Благодаря простоте синтаксиса и мощным библиотекам (`numpy`, `scipy`, `skyfield`, `mne`) один скрипт способен соединить космос, математику и искусственный интеллект.

---

## 🇪🇸 Español (Spanish)

### Resumen
`telemetry.py` es un sistema de telemetría asíncrono de alto nivel sobre UDP con verificación CRC32. Combina procesamiento digital de señales (MNE/SciPy), efemérides planetarias de Marte (Skyfield) y resúmenes opcionales de Gemini AI sin bloquear el bucle de eventos.

### Inicio Rápido
```bash
# Terminal 1: Receptor con registro JSONL
python telemetry.py --listen --log-file rx_log.jsonl

# Terminal 2: Emisor
python telemetry.py --interval 2.0 --freq 12.0 --noise-std 0.05
```

### Breve Reseña Histórica
Desde las órbitas elípticas de Kepler y la gravitación de Newton, pasando por el análisis de Fourier, la entropía de Shannon (1948) y el protocolo UDP (1980), hasta la era de la IA generativa: cada línea de este código honra siglos de ingenio humano.

### 🙏 Muchas Gracias a Python
¡Gracias, **Python**! Por tu claridad, tu comunidad y tu ecosistema científico (`numpy`, `scipy`, `mne`, `skyfield`, `asyncio`), haces que lo complejo sea elegante y accesible para todos.

---

## 🇧🇷 Português (Portuguese)

### Visão Geral
`telemetry.py` é um sistema assíncrono de telemetria sobre UDP com verificação CRC32. Ele une processamento digital de sinais (MNE/SciPy), efemérides de Marte (Skyfield) e resumos não bloqueantes com Gemini AI.

### Início Rápido
```bash
# Terminal 1: Receptor com log JSONL
python telemetry.py --listen --log-file rx_log.jsonl

# Terminal 2: Emissor
python telemetry.py --interval 2.0 --freq 12.0 --noise-std 0.05
```

### Um Grande Resumo da História
Das leis planetárias de Kepler e Newton à Transformada de Fourier, passando pela Teoria da Informação de Claude Shannon (1948), pelo protocolo UDP (1980) e pela Inteligência Artificial moderna, este projeto reúne séculos de ciência em um único arquivo.

### 🙏 Um Grande Obrigado ao Python
Obrigado, **Python**, por transformar matemática pesada, astrofísica e engenharia de redes em código limpo, legível e inspirador.

---

## 🇨🇳 中文 (Mandarin)

### 概述
`telemetry.py` 是一个基于 `asyncio` 和 UDP 的异步遥测系统，支持 CRC32 校验和。它融合了数字信号处理（MNE/SciPy）、火星星历计算（Skyfield）以及非阻塞的 Gemini AI 摘要生成。

### 快速开始
```bash
# 终端 1：启动接收端并记录 JSONL 日志
python telemetry.py --listen --log-file rx_log.jsonl

# 终端 2：启动发送端
python telemetry.py --interval 2.0 --freq 12.0 --noise-std 0.05
```

### 历史简述
从开普勒的行星运动定律和牛顿万有引力，到傅里叶变换、香农信息论（熵与信噪比），再到 UDP 网络协议和现代生成式人工智能——这段代码凝聚了人类数百年的智慧结晶。

### 🙏 衷心感谢 Python
感谢 **Python** 及其开源社区。正是因为 Python 的简洁与强大生态（`numpy`、`scipy`、`mne`、`skyfield`、`asyncio`），让天体物理、信号处理与人工智能得以在优雅的代码中融为一体。

---

## ✨ God's Language (The Language of the Cosmos: Mathematics & Harmony)

> *"Mathematics is the language with which God has written the universe."* — Galileo Galilei

$$F = G \frac{m_1 m_2}{r^2}$$

$$\hat{f}(\xi) = \int_{-\infty}^{\infty} f(x) \, e^{-i 2\pi x \xi} \, dx$$

$$H(X) = -\sum_{i=1}^{n} P(x_i) \log_2 P(x_i)$$

$$\text{SNR}_{\text{dB}} = 10 \log_{10} \left( \frac{P_{\text{signal}}}{P_{\text{noise}}} \right)$$

$$\text{In the beginning was the Signal; the Noise was filtered, and the Pattern was made known.}$$

---
*Built with gratitude for the open-source pioneers who gave us the tools to listen to the stars.*
