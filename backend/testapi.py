import asyncio
import aiohttp
import socket

IP = "141.94.94.242"
ADMIN_PATH = "lhyJwnjNqwYRjc"
API_KEY = "dc6243c8-b27e-4085-b80d-0289789cae87"
URL = f"https://{IP}/{ADMIN_PATH}/api/v2/admin/user/"

async def test():
    print(f"--- Начинаю проверку связи с {IP} ---")
    
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        result = sock.connect_ex((IP, 443))
        if result == 0:
            print("✅ Порт 443 ОТКРЫТ (TCP Connection OK)")
        else:
            print(f"❌ Порт 443 ЗАКРЫТ. Ошибка: {result}")
            return
    except Exception as e:
        print(f"❌ Ошибка сокета: {e}")
        return

    print(f"--- Пробую отправить запрос на API ---")
    headers = {"hiddify-api-key": API_KEY, "Content-Type": "application/json"}
    connector = aiohttp.TCPConnector(ssl=False)
    timeout = aiohttp.ClientTimeout(total=20)
    
    try:
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            async with session.get(URL, headers=headers) as resp:
                print(f"Статус ответа: {resp.status}")
                text = await resp.text()
                print(f"Ответ сервера (первые 100 симв): {text[:100]}")
                if resp.status == 200:
                    print("🚀 ПОБЕДА! API работает корректно.")
                else:
                    print("⚠️ Сервер ответил, но API вернуло ошибку.")
    except Exception as e:
        print(f"💥 Финальный краш: {e}")

asyncio.run(test())