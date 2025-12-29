#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram Bot для моніторингу Token Transfers (BEP-20) на BSCScan
Дозволяє додавати гаманці для відслідковування і отримувати сповіщення про нові трансфери
Оптимізований для Render.com
"""

import requests
import json
import time
from datetime import datetime
import os
from collections import defaultdict

# ============ НАЛАШТУВАННЯ ============
# Читаємо дані з Environment Variables (для Render)
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "****052789:AAFNCng8sOPW5EPKkJxNFuNtQwhFZ4r****")
CHAT_ID = os.getenv("CHAT_ID", "***481***")
BSCSCAN_API_KEY = os.getenv("BSCSCAN_API_KEY", "***3JH89Y726YZ14VR4GZMIFNYNT4I3***")

BSCSCAN_API_URL = "https://api.bscscan.com/api"
WALLETS_FILE = "wallets_to_monitor.json"
LAST_TXNS_FILE = "last_txns.json"

# Інтервал перевірки в секундах (30 сек - безпечно, щоб не перевищити ліміт API)
CHECK_INTERVAL = 30

# ============ ДОПОМІЖНІ ФУНКЦІЇ ============

def send_telegram_message(message):
    """Надіслати повідомлення в Telegram"""
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        payload = {
            "chat_id": CHAT_ID,
            "text": message,
            "parse_mode": "HTML"
        }
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code == 200:
            return True
        else:
            print(f"❌ Помилка відправки: {response.text}")
            return False
    except Exception as e:
        print(f"❌ Помилка з'єднання з Telegram: {e}")
        return False

def load_wallets():
    """Завантажити список гаманців для моніторингу"""
    if os.path.exists(WALLETS_FILE):
        try:
            with open(WALLETS_FILE, 'r') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_wallets(wallets):
    """Зберегти список гаманців"""
    with open(WALLETS_FILE, 'w') as f:
        json.dump(wallets, f, indent=2, ensure_ascii=False)

def load_last_txns():
    """Завантажити останні відомі транзакції"""
    if os.path.exists(LAST_TXNS_FILE):
        try:
            with open(LAST_TXNS_FILE, 'r') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_last_txns(txns):
    """Зберегти останні транзакції"""
    with open(LAST_TXNS_FILE, 'w') as f:
        json.dump(txns, f, indent=2)

def get_token_transfers(address):
    """
    Отримати список Token Transfers (BEP-20) для адреси з BSCScan API
    Це ДУЖЕ важливо - перевіряємо саме токен-трансфери, не звичайні транзакції!
    """
    try:
        params = {
            "module": "account",
            "action": "tokentx",  # <<<< КЛЮЧОВА ЧАСТИНА! tokentx = Token Transfers
            "address": address,
            "startblock": 0,
            "endblock": 99999999,
            "sort": "desc",
            "apikey": BSCSCAN_API_KEY
        }
        
        response = requests.get(BSCSCAN_API_URL, params=params, timeout=10)
        data = response.json()
        
        if data["status"] == "1":
            return data.get("result", [])
        else:
            print(f"⚠️ API відповідь: {data.get('message', 'Невідома помилка')}")
            return []
    except Exception as e:
        print(f"❌ Помилка при запиті до BSCScan: {e}")
        return []

def format_transfer_message(transfer, wallet_name):
    """Форматувати повідомлення про трансфер для Telegram"""
    from_addr = transfer.get('from', 'N/A')[:10] + '...'
    to_addr = transfer.get('to', 'N/A')[:10] + '...'
    value = transfer.get('value', '0')
    decimals = int(transfer.get('tokenDecimal', '0'))
    
    # Конвертувати значення з урахуванням decimals
    if decimals > 0:
        amount = float(value) / (10 ** decimals)
    else:
        amount = float(value)
    
    token_name = transfer.get('tokenName', 'Unknown Token')
    token_symbol = transfer.get('tokenSymbol', 'N/A')
    hash_tx = transfer.get('hash', 'N/A')
    
    message = (
        f"<b>💰 Новий Token Transfer!</b>\n\n"
        f"<b>Гаманець:</b> {wallet_name}\n"
        f"<b>Токен:</b> {token_name} ({token_symbol})\n"
        f"<b>Кількість:</b> {amount:.10g}\n"
        f"<b>Від:</b> <code>{from_addr}</code>\n"
        f"<b>Кому:</b> <code>{to_addr}</code>\n"
        f"<b>Txn Hash:</b> <code>{hash_tx[:16]}...</code>\n"
        f"<b>Час:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        f"<a href='https://bscscan.com/tx/{hash_tx}'>Переглянути на BSCScan</a>"
    )
    
    return message

def check_new_transfers():
    """Перевірити нові трансфери для всіх гаманців"""
    wallets = load_wallets()
    last_txns = load_last_txns()
    
    if not wallets:
        print("⚠️ Немає гаманців для моніторингу. Додайте гаманці через меню.")
        return
    
    print(f"\n🔍 Перевірка ({datetime.now().strftime('%H:%M:%S')})...")
    
    for address, wallet_name in wallets.items():
        transfers = get_token_transfers(address)
        
        if not transfers:
            print(f"  • {wallet_name}: немає трансферів")
            continue
        
        # Отримати останні відомі трансакції для цього гаманця
        known_hashes = set(last_txns.get(address, []))
        new_transfers = []
        
        for transfer in transfers:
            tx_hash = transfer.get('hash', '')
            if tx_hash and tx_hash not in known_hashes:
                new_transfers.append(transfer)
                known_hashes.add(tx_hash)
        
        if new_transfers:
            print(f"  ✅ {wallet_name}: {len(new_transfers)} новий(-х) трансфер(-и)")
            
            # Надіслати сповіщення про кожен новий трансфер
            for transfer in new_transfers:
                message = format_transfer_message(transfer, wallet_name)
                send_telegram_message(message)
                time.sleep(1)  # Затримка між повідомленнями
        else:
            print(f"  • {wallet_name}: немає нових трансферів")
        
        # Зберегти останні транзакції (зберігаємо максимум 100 останніх)
        last_txns[address] = list(known_hashes)[-100:]
    
    save_last_txns(last_txns)

def add_wallet():
    """Додати новий гаманець для моніторингу"""
    address = input("\n📝 Введіть адресу гаманця (з 0x): ").strip()
    
    # Базова валідація адреси
    if not address.startswith('0x') or len(address) != 42:
        print("❌ Невалідна адреса! Мусить починатися з 0x і містити 40 символів.")
        return
    
    address = address.lower()
    
    wallet_name = input("📛 Як назвати цей гаманець? (наприклад: 'My Wallet' або 'Friend Bob'): ").strip()
    
    if not wallet_name:
        wallet_name = f"Wallet {address[:8]}"
    
    wallets = load_wallets()
    
    if address in wallets:
        print(f"⚠️ Цей гаманець вже в списку: {wallets[address]}")
        return
    
    wallets[address] = wallet_name
    save_wallets(wallets)
    
    # Отримати поточні трансакції як базовану для порівняння
    transfers = get_token_transfers(address)
    last_txns = load_last_txns()
    if transfers:
        last_txns[address] = [t.get('hash', '') for t in transfers[:50]]
    save_last_txns(last_txns)
    
    print(f"✅ Гаманець '{wallet_name}' додано до моніторингу!")
    send_telegram_message(f"✅ Гаманець '<b>{wallet_name}</b>' ({address}) додано до моніторингу!")

def remove_wallet():
    """Видалити гаманець зі списку"""
    wallets = load_wallets()
    
    if not wallets:
        print("⚠️ Немає гаманців для видалення.")
        return
    
    print("\n📋 Поточні гаманці:")
    addresses = list(wallets.keys())
    for i, (addr, name) in enumerate(wallets.items(), 1):
        print(f"  {i}. {name} ({addr})")
    
    try:
        choice = int(input("\nВиберіть номер для видалення (0 для скасування): "))
        if choice == 0:
            return
        if 1 <= choice <= len(addresses):
            address = addresses[choice - 1]
            name = wallets[address]
            del wallets[address]
            save_wallets(wallets)
            print(f"✅ Гаманець '{name}' видалено!")
            send_telegram_message(f"✅ Гаманець '<b>{name}</b>' видалено з моніторингу.")
        else:
            print("❌ Невалідний вибір.")
    except ValueError:
        print("❌ Введіть число.")

def list_wallets():
    """Показати список всіх гаманців"""
    wallets = load_wallets()
    
    if not wallets:
        print("⚠️ Немає гаманців для моніторингу.")
        return
    
    print("\n📋 Гаманці для моніторингу:")
    for i, (address, name) in enumerate(wallets.items(), 1):
        print(f"  {i}. {name}")
        print(f"     Адреса: {address}")
        print(f"     BSCScan: https://bscscan.com/address/{address}#tokentxns")
        print()

def show_menu():
    """Показати меню"""
    print("\n" + "="*50)
    print("  🤖 WALLET TRANSFER MONITOR")
    print("="*50)
    print("1. ➕ Додати новий гаманець")
    print("2. 🗑️  Видалити гаманець")
    print("3. 📋 Показати список гаманців")
    print("4. ▶️  Запустити моніторинг")
    print("5. ❌ Вихід")
    print("="*50)

def main():
    """Основна функція"""
    # Перевіряємо, чи працює на Render
    is_render = os.getenv("RENDER") == "true"
    
    print("\n🚀 Запуск Wallet Transfer Monitor...")
    send_telegram_message("🚀 Wallet Transfer Monitor запущено!")
    
    if is_render:
        # На Render - запускаємо монітор автоматично в режимі worker
        print("📡 Режим Render (автоматичний моніторинг 24/7)...")
        try:
            while True:
                check_new_transfers()
                time.sleep(CHECK_INTERVAL)
        except KeyboardInterrupt:
            print("\n⏹️  Моніторинг зупинено.")
            send_telegram_message("⏹️ Моніторинг зупинено.")
    else:
        # Локально - показуємо меню
        while True:
            show_menu()
            choice = input("\nВиберіть опцію (1-5): ").strip()
            
            if choice == "1":
                add_wallet()
            elif choice == "2":
                remove_wallet()
            elif choice == "3":
                list_wallets()
            elif choice == "4":
                print("\n▶️  Моніторинг запущено. Натисніть Ctrl+C для зупинки...")
                try:
                    while True:
                        check_new_transfers()
                        time.sleep(CHECK_INTERVAL)
                except KeyboardInterrupt:
                    print("\n⏹️  Моніторинг зупинено.")
                    send_telegram_message("⏹️ Моніторинг зупинено.")
            elif choice == "5":
                print("👋 До побачення!")
                send_telegram_message("👋 Wallet Transfer Monitor завершено.")
                break
            else:
                print("❌ Невалідний вибір. Спробуйте знову.")

if __name__ == "__main__":
    main()