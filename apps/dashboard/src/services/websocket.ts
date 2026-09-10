import { ThreatEvent } from '../types/threat';

type EventHandler = (event: ThreatEvent) => void;

class WebSocketClient {
  private ws: WebSocket | null = null;
  private handlers: Set<EventHandler> = new Set();
  private reconnectTimeout: any = null;
  private isConnected = false;

  public connect(url = `ws://${window.location.host}/ws/events`): void {
    if (this.ws) {
      this.ws.close();
    }

    try {
      this.ws = new WebSocket(url);

      this.ws.onopen = () => {
        this.isConnected = true;
        console.log('[IBVAP WS] Connected to live threat stream');
      };

      this.ws.onmessage = (messageEvent) => {
        try {
          const data: ThreatEvent = JSON.parse(messageEvent.data);
          this.handlers.forEach((handler) => handler(data));
        } catch (e) {
          console.error('[IBVAP WS] Error parsing message:', e);
        }
      };

      this.ws.onclose = () => {
        this.isConnected = false;
        this.scheduleReconnect();
      };

      this.ws.onerror = () => {
        this.isConnected = false;
        if (this.ws) this.ws.close();
      };
    } catch (err) {
      this.scheduleReconnect();
    }
  }

  private scheduleReconnect(): void {
    if (this.reconnectTimeout) return;
    this.reconnectTimeout = setTimeout(() => {
      this.reconnectTimeout = null;
      this.connect();
    }, 4000);
  }

  public subscribe(handler: EventHandler): () => void {
    this.handlers.add(handler);
    return () => {
      this.handlers.delete(handler);
    };
  }

  public getStatus(): boolean {
    return this.isConnected;
  }
}

export const wsClient = new WebSocketClient();
