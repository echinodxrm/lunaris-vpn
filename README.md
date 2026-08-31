# 🌙 Lunaris VPN — Full-Stack Telegram Mini App & Bot Infrastructure

A production-ready, full-stack ecosystem designed to manage and deliver VPN subscriptions through a **Telegram Mini App (TMA)** and **Telegram Bot**. Built with a sleek Apple-style glassmorphism UI, **FastAPI** backend, **Aiogram 3**, and **Hiddify Manager API** integration.

---

## ✨ System Architecture & Key Features

### 🎨 Frontend (Telegram Mini App)
* **Modern Glassmorphism UI:** Built with **Vue 3**, **Pinia**, and **Tailwind CSS** featuring dynamic blur effects, animations, and responsive layouts.
* **Native Telegram Integration:** Seamless authentication using Telegram `initData` verification.
* **Interactive Views:** Includes dashboard tracking, real-time connection status, subscription plans, and QR modal triggers.

### ⚙️ Backend & API
* **Asynchronous Core:** Powered by **FastAPI** for API endpoints and **Aiogram 3** for Telegram Bot interactions[cite: 19].
* **Payment Gateways:** Built-in webhooks and handlers for Telegram Stars and Kaspi payments[cite: 19].
* **VPN Management:** Hiddify API integration for dynamic UUID key generation, connection limits, and subscription lifecycle management[cite: 19].
* **Security & Auth:** Strict validation of Telegram Mini App authentication tokens[cite: 19].

### 🐳 Infrastructure
* **Multi-Container Orchestration:** Fully dockerized backend, Nginx frontend, PostgreSQL database, and Redis cache via Docker Compose[cite: 19].

---

## 🛠 Tech Stack

* **Backend:** Python 3.11+, FastAPI, Aiogram 3, Pydantic, Hiddify REST API[cite: 19].
* **Database & Caching:** PostgreSQL, Alembic (migrations), Redis[cite: 19].
* **DevOps:** Docker, Docker Compose[cite: 19].

---

## 📁 Project Structure

```text
lunaris_vpn/
├── backend/                     # System Core (FastAPI + Aiogram 3)[cite: 19]
│   ├── app/
│   │   ├── api/                 # REST API & Webhook endpoints[cite: 19]
│   │   ├── bot/                 # Aiogram Telegram Bot handlers & keyboards[cite: 19]
│   │   ├── core/                # Configuration & Telegram initData security[cite: 19]
│   │   ├── db/                  # PostgreSQL ORM models & Alembic migrations[cite: 19]
│   │   ├── services/            # Hiddify API, VPN engine & payment providers[cite: 19]
│   │   └── main.py              # Application entry point[cite: 19]
│   ├── requirements.txt         # Backend dependencies[cite: 19]
│   └── Dockerfile               # Backend container configuration[cite: 19]
│
├── frontend/                    
│   ├── src/                     
│   ├── package.json
│   ├── tailwind.config.js       
│   └── Dockerfile              
│
├── infra/                       # Infrastructure & Deployment[cite: 19]
│   ├── docker-compose.yml       # Services: Backend, Frontend, Postgres, Redis[cite: 19]
│   └── .env.example             # Environment variable template[cite: 19]
│
└── README.md                    # System documentation[cite: 19]
