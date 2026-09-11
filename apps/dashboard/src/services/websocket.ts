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
          if (!messageEvent.data) return;
          const raw = JSON.parse(messageEvent.data);

          // Ignore background heartbeat pings
          if (raw.type === 'heartbeat' || raw.type === 'pong') {
            return;
          }

          // Handle initial snapshot or wrapped payloads
          if (raw.type === 'snapshot' && Array.isArray(raw.data)) {
            if (raw.data.length > 0) {
              const first = raw.data[0];
              if (first && first.camera_id) {
                this.handlers.forEach((handler) => handler(first));
              }
            }
            return;
          }

          // Handle real-time targets.update frame
          if (raw.type === 'targets.update' && raw.data) {
            this.handlers.forEach((handler) => handler(raw.data));
            return;
          }

          const event: ThreatEvent = raw.data && typeof raw.data === 'object' ? raw.data : raw;
          if (event && (event.camera_id || event.event_id || event.track_id || (event as any).targets)) {
            this.handlers.forEach((handler) => handler(event));
          }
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
