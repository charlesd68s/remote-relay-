"""
SERVEUR RELAIS SIMPLE
À héberger sur Render.com, Railway.app ou Heroku (GRATUIT)

Ce serveur fait le pont entre ton cousin et toi
Il gère les codes de connexion comme AnyDesk
"""

import socket
import threading
import json
import random
import string
from datetime import datetime

# Sessions actives : {code: {host_socket, client_socket, info}}
sessions = {}
lock = threading.Lock()

def generate_code():
    """Génère un code de 6 caractères"""
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

def handle_host(sock, addr):
    """Gère le PC hôte (celui qu'on veut contrôler)"""
    try:
        # Génère un code unique
        code = generate_code()
        while code in sessions:
            code = generate_code()
        
        # Reçoit les infos du PC
        data = sock.recv(1024).decode()
        info = json.loads(data)
        
        # Enregistre la session
        with lock:
            sessions[code] = {
                'host': sock,
                'client': None,
                'info': info,
                'created': datetime.now()
            }
        
        # Envoie le code au host
        sock.send(json.dumps({'code': code}).encode())
        
        print(f"[+] Host connecté: {info.get('pc_name')} - Code: {code}")
        
        # Attend qu'un client se connecte
        while sessions.get(code, {}).get('client') is None:
            import time
            time.sleep(0.5)
        
        client_sock = sessions[code]['client']
        
        print(f"[+] Session {code} établie - Relais actif")
        
        # Relaye les données dans les deux sens
        def relay_host_to_client():
            while True:
                try:
                    data = sock.recv(65536)
                    if not data:
                        break
                    client_sock.send(data)
                except:
                    break
        
        def relay_client_to_host():
            while True:
                try:
                    data = client_sock.recv(65536)
                    if not data:
                        break
                    sock.send(data)
                except:
                    break
        
        t1 = threading.Thread(target=relay_host_to_client)
        t2 = threading.Thread(target=relay_client_to_host)
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        
    except Exception as e:
        print(f"[-] Erreur host: {e}")
    finally:
        with lock:
            if code in sessions:
                del sessions[code]
        try:
            sock.close()
        except:
            pass
        print(f"[-] Session {code} terminée")

def handle_client(sock, addr):
    """Gère le client (celui qui contrôle)"""
    try:
        # Reçoit le code de connexion
        data = sock.recv(1024).decode()
        request = json.loads(data)
        code = request.get('code', '').upper()
        
        # Vérifie si la session existe
        if code not in sessions:
            sock.send(json.dumps({'error': 'Code invalide'}).encode())
            sock.close()
            return
        
        # Vérifie qu'il n'y a pas déjà un client
        if sessions[code]['client'] is not None:
            sock.send(json.dumps({'error': 'Session déjà utilisée'}).encode())
            sock.close()
            return
        
        # Enregistre le client
        with lock:
            sessions[code]['client'] = sock
        
        # Envoie confirmation
        info = sessions[code]['info']
        sock.send(json.dumps({'success': True, 'info': info}).encode())
        
        print(f"[+] Client connecté à la session {code}")
        
        # Le relais est géré dans handle_host
        # On attend juste que la connexion se ferme
        while True:
            import time
            time.sleep(1)
            if code not in sessions:
                break
        
    except Exception as e:
        print(f"[-] Erreur client: {e}")
    finally:
        try:
            sock.close()
        except:
            pass

def main():
    """Serveur principal"""
    HOST_PORT = 5555  # Port pour les hôtes
    CLIENT_PORT = 5556  # Port pour les clients
    
    # Socket pour les hôtes
    host_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    host_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    host_server.bind(('0.0.0.0', HOST_PORT))
    host_server.listen(10)
    
    # Socket pour les clients
    client_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    client_server.bind(('0.0.0.0', CLIENT_PORT))
    client_server.listen(10)
    
    print(f"[*] Serveur relais démarré")
    print(f"[*] Port hôtes: {HOST_PORT}")
    print(f"[*] Port clients: {CLIENT_PORT}")
    
    # Thread pour accepter les hôtes
    def accept_hosts():
        while True:
            sock, addr = host_server.accept()
            threading.Thread(target=handle_host, args=(sock, addr), daemon=True).start()
    
    # Thread pour accepter les clients
    def accept_clients():
        while True:
            sock, addr = client_server.accept()
            threading.Thread(target=handle_client, args=(sock, addr), daemon=True).start()
    
    threading.Thread(target=accept_hosts, daemon=True).start()
    threading.Thread(target=accept_clients, daemon=True).start()
    
    # Garde le serveur actif
    while True:
        import time
        time.sleep(60)
        # Nettoie les vieilles sessions (>24h)
        with lock:
            now = datetime.now()
            to_delete = []
            for code, session in sessions.items():
                if (now - session['created']).seconds > 86400:
                    to_delete.append(code)
            for code in to_delete:
                del sessions[code]

if __name__ == "__main__":
    main()
