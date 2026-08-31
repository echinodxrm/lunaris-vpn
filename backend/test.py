import urllib.parse
import urllib.request
import urllib.error
import json
import uuid
import os
import time


DE_IP = "82.25.60.181"
DE_SNI = "www.yandex.com"
DE_API_KEY = "83863ca0-c856-417c-ab5b-70ff4d02cdcd"
DE_API_URL = f"http://{DE_IP}/Qb2PvWUjRa3j/api/v2/admin/user/"

XRAY_CONFIG_PATH = "/opt/hiddify-manager/xray/configs/05_inbounds_02_reality_main.json"


def create_user_via_api(uid: str, name: str) -> str:
    print(f"[~] Стучимся в API Hiddify для создания юзера: {name}...")
    
    payload = {
        "uuid": uid,
        "name": name,
        "usage_limit_GB": 50,
        "package_days": 7,
        "mode": "no_reset",
        "enable": True,
        "ed25519_public_key": ""  
    }
    
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(DE_API_URL, data=data, method="POST")
    req.add_header("Hiddify-API-Key", DE_API_KEY)
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", "Mozilla/5.0") 
    
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            if response.status in (200, 201):
                resp_body = response.read().decode('utf-8')
                server_data = json.loads(resp_body)
                actual_uuid = server_data.get("uuid", uid)
                
                print(f"[+] Успех! Сервер записал пользователя с UUID: {actual_uuid}")
                return actual_uuid
            else:
                print(f"[-] Неизвестная ошибка: {response.status}")
                return None
    except urllib.error.HTTPError as e:
        error_msg = e.read().decode('utf-8')
        print(f"[-] Ошибка API ({e.code}): {error_msg}")
        return None
    except urllib.error.URLError as e:
        print(f"[-] Ошибка сети: {e}")
        return None


def get_live_keys():
    print("[~] Подтягиваем ключи Reality...")
    
    # Если запускаем на Windows, берем захардкоженные ключи
    if os.name == 'nt' or not os.path.exists(XRAY_CONFIG_PATH):
        print("[!] Скрипт запущен не на сервере. Использую известные ключи.")
        return {
            "pbk": "o8f3PKNUsO6pLYpkMTaoQaGyY5zCqXvfZSPozJEMXFo",
            "sid": "3f0cc5e852ea4a5c"
        }
        
    try:
        with open(XRAY_CONFIG_PATH, 'r') as f:
            data = json.load(f)
            r_settings = data['inbounds'][0]['streamSettings']['realitySettings']
            print("[+] Ключи успешно извлечены прямо из ядра Xray!")
            return {
                "pbk": r_settings['publicKey'],
                "sid": r_settings['shortIds'][0]
            }
    except Exception as e:
        print(f"[-] Ошибка чтения Xray: {e}")
        return {
            "pbk": "o8f3PKNUsO6pLYpkMTaoQaGyY5zCqXvfZSPozJEMXFo",
            "sid": "3f0cc5e852ea4a5c"
        }


def build_vless_de(uid: str, pbk: str, sid: str) -> str:
    params = {
        "type": "tcp",
        "security": "reality",
        "pbk": pbk,
        "sid": sid,
        "sni": DE_SNI,
        "host": DE_SNI,
        "fp": "chrome",
        "flow": "xtls-rprx-vision",
        "encryption": "none"
    }
    query = urllib.parse.urlencode(params)
    return f"vless://{uid}@{DE_IP}:443?{query}#Lunaris|TEST|Auto"


if __name__ == "__main__":
    print("\n" + "="*50)
    print("🚀 LUNARIS CORE PRO: AUTO-DEPLOY TEST")
    print("="*50)
    

    initial_uid = str(uuid.uuid4())
    test_name = f"TestPro_{str(uuid.uuid4())[:4]}"
    
    actual_uuid = create_user_via_api(initial_uid, test_name)
    
    if actual_uuid:
        if os.name != 'nt':
            print("[~] Пересобираем конфиги Xray на сервере...")
            os.system("hiddify apply-configs > /dev/null 2>&1")
            time.sleep(2)
            print("[+] Конфиги обновлены!")
        else:
            print("[~] Пропускаем apply-configs (запущено с Windows). Убедись, что юзер применился на сервере.")
        
        keys = get_live_keys()

        final_link = build_vless_de(actual_uuid, keys["pbk"], keys["sid"])
        
        print("\n" + "="*50)
        print("✅ УСПЕШНО! ПОЛНЫЙ ЦИКЛ ЗАВЕРШЕН")
        print(f"Имя в панели: {test_name}")
        print(f"UUID:         {actual_uuid}")
        print(f"Public Key:   {keys['pbk']}")
        print("="*50)
        print("\nКОПИРУЙ ЭТУ ССЫЛКУ В NEKOBOX:\n")
        print(final_link)
        print("\n" + "="*50 + "\n")
    else:
        print("\n[!] СОЗДАНИЕ ПРЕРВАНО ИЗ-ЗА ОШИБКИ API.\n")