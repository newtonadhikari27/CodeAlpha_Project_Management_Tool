/* ==========================================================================
 * TaskFlow – websocket.js
 * WebSocket manager: JWT query-param auth, auto reconnect with exponential
 * backoff (after refreshing the access token), dispatch by message type.
 * ========================================================================== */
'use strict';

class SocketManager {
  constructor() {
    this.sockets = new Map();     // name -> WebSocket
    this.retryCounts = new Map(); // name -> attempts
    this.listeners = new Map();   // name -> Set<fn>
    this.maxRetries = 6;
  }

  _url(path) {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const token = TF.access() || '';
    return `${proto}//${window.location.host}${path}?token=${encodeURIComponent(token)}`;
  }

  /**
   * connect('board', `/ws/projects/1/board/`)
   * Reconnects automatically unless close code 4003 (not a member) or the
   * retry limit is reached.
   */
  connect(name, path) {
    if (!TF.access()) return null;
    this.close(name, true);
    this.retryCounts.set(name, this.retryCounts.get(name) || 0);

    const ws = new WebSocket(this._url(path));
    this.sockets.set(name, ws);
    ws._name = name;
    ws._path = path;

    ws.onopen = () => {
      this.retryCounts.set(name, 0);
      console.info(`[ws] ${name} connected`);
    };

    ws.onmessage = (event) => {
      let data = null;
      try { data = JSON.parse(event.data); } catch { return; }
      const handlers = this.listeners.get(name);
      if (handlers) handlers.forEach((fn) => { try { fn(data); } catch (err) { console.error(err); } });
    };

    ws.onclose = (event) => {
      if (this.sockets.get(name) !== ws) return; // replaced by a newer socket
      this.sockets.delete(name);
      if (event.code === 4001) {
        // token expired -> refresh once and reconnect
        TF.tryRefresh().then((ok) => { if (ok) this.connect(name, path); });
        return;
      }
      if (event.code === 4003) {
        console.warn(`[ws] ${name} rejected: not a project member`);
        this._emitStatus(name, 'forbidden');
        return;
      }
      const attempts = this.retryCounts.get(name) || 0;
      if (attempts >= this.maxRetries) {
        console.warn(`[ws] ${name} gave up after ${attempts} retries`);
        this._emitStatus(name, 'offline');
        return;
      }
      const delay = Math.min(1000 * 2 ** attempts, 15000);
      this.retryCounts.set(name, attempts + 1);
      setTimeout(() => this.connect(name, path), delay);
    };

    ws.onerror = () => { /* onclose always follows an error */ };
    return ws;
  }

  on(name, handler) {
    if (!this.listeners.has(name)) this.listeners.set(name, new Set());
    this.listeners.get(name).add(handler);
    return () => this.listeners.get(name).delete(handler);
  }

  onStatus(name, handler) {
    this._statusHandlers = this._statusHandlers || new Map();
    if (!this._statusHandlers.has(name)) this._statusHandlers.set(name, new Set());
    this._statusHandlers.get(name).add(handler);
  }
  _emitStatus(name, status) {
    const handlers = this._statusHandlers && this._statusHandlers.get(name);
    if (handlers) handlers.forEach((fn) => fn(status));
  }

  send(name, payload) {
    const ws = this.sockets.get(name);
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(payload));
      return true;
    }
    return false;
  }

  close(name, permanent = false) {
    const ws = this.sockets.get(name);
    if (ws) {
      if (permanent) ws._name = null; // suppress reconnect logic
      this.sockets.delete(name);
      try { ws.close(); } catch { /* already closed */ }
    }
  }

  closeAll() {
    [...this.sockets.keys()].forEach((name) => this.close(name, true));
  }
}

window.Sockets = new SocketManager();
window.addEventListener('beforeunload', () => window.Sockets.closeAll());
