import ngrok
import time
import sys

def main():
    token = "3FaL5dwZ9zGTF3KW7VPk0dLSdh2_36spDGVSnbNL6qXVuVx9x"
    domain = "flint-criteria-smog.ngrok-free.dev"
    
    print("Setting authtoken...")
    ngrok.set_auth_token(token)
    
    print(f"Starting tunnel on port 8000 for domain '{domain}'...")
    try:
        listener = ngrok.forward(8000, domain=domain)
        print("Tunnel is ONLINE!")
        print(f"Public URL: {listener.url()}")
        print("Keep this terminal open to keep the tunnel online.")
        
        while True:
            time.sleep(1)
    except Exception as e:
        print(f"Error starting tunnel: {e}")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nTunnel closed.")
