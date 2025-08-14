import asyncio
import websockets
import json
import threading
import time
from card_guesser import CardGuesser

clients = []
guesser = None
start_time = 0
max_attempts = 1000

async def handle_client(websocket, path):
    clients.append(websocket)
    try:
        async for message in websocket:
            data = json.loads(message)
            handle_action(data)
    finally:
        clients.remove(websocket)

def handle_action(data):
    global guesser
    action = data.get('action')
    
    if action == 'start' and not guesser:
        start_guessing()
    elif action == 'stop' and guesser:
        guesser.stop()
    elif action == 'rotate' and guesser:
        guesser.proxy_system.rotate_tor()
    elif action == 'change_strategy' and guesser:
        new_strategy = 'tor' if CONFIG['proxy_strategy'] != 'tor' else 'mixed'
        CONFIG['proxy_strategy'] = new_strategy
        broadcast_system_info()

def broadcast(data):
    for client in clients:
        asyncio.create_task(client.send(json.dumps(data)))

def start_guessing():
    global guesser, start_time
    guesser = CardGuesser()
    start_time = time.time()
    
    # بدء التخمين في خيط منفصل
    thread = threading.Thread(target=run_guesser)
    thread.daemon = True
    thread.start()

def run_guesser():
    for event in guesser.run_generator():  # ستحتاج لتحويل run إلى مولد
        broadcast(event)
        
        # تحديث الإحصائيات
        if event['type'] == 'attempt':
            successes = event['success_count']
            attempts = event['attempt_count']
            elapsed = time.time() - start_time
            success_rate = (successes / attempts * 100) if attempts else 0
            
            broadcast({
                'type': 'stats',
                'attempts': attempts,
                'successes': successes,
                'successRate': round(success_rate, 1),
                'elapsed': elapsed,
                'maxAttempts': max_attempts
            })
            
            # تحديث معلومات النظام
            broadcast_system_info()

def broadcast_system_info():
    if not guesser: return
    
    proxy_type = "TOR" if "socks5" in guesser.proxy_system.current_proxy else "Public"
    tor_layer = guesser.proxy_system.current_tor_layer + 1
    
    broadcast({
        'type': 'system',
        'proxyType': f"{proxy_type} Layer {tor_layer}",
        'ip': "مخفية",
        'userAgent': guesser.current_user_agent[:50] + "..." if guesser.current_user_agent else "غير معروف",
        'torLayer': f"{tor_layer}/{CONFIG['max_depth']}",
        'status': "جاري التشغيل"
    })

async def main():
    server = await websockets.serve(handle_client, "localhost", 8765)
    print("خادم المراقبة يعمل على ws://localhost:8765")
    await server.wait_closed()

if __name__ == "__main__":
    asyncio.run(main())