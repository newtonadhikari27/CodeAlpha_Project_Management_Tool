/* ==========================================================================
 * TaskFlow – main.js
 * Shared utilities: API client (JWT + auto refresh), toasts, modals,
 * avatars, date helpers, icons, and the app shell (sidebar + topbar).
 * Loaded first on every page.
 * ========================================================================== */
'use strict';

const TF = (window.TF = {
  clientId: (crypto.randomUUID ? crypto.randomUUID() : 'c-' + Math.random().toString(36).slice(2)),
  keys: { access: 'tf_access', refresh: 'tf_refresh', user: 'tf_user' },
  pages: {
    landing: '/', login: '/login/', register: '/register/', dashboard: '/dashboard/',
    projects: '/projects/', 'project-details': '/project-details/', board: '/board/',
    'task-details': '/task-details/', notifications: '/notifications/', profile: '/profile/',
  },
});

/* ------------------------------------------------------------ auth state */
TF.user = () => {
  try { return JSON.parse(localStorage.getItem(TF.keys.user) || 'null'); }
  catch { return null; }
};
TF.access = () => localStorage.getItem(TF.keys.access);
TF.refreshToken = () => localStorage.getItem(TF.keys.refresh);
TF.setSession = ({ access, refresh, user }) => {
  if (access) localStorage.setItem(TF.keys.access, access);
  if (refresh) localStorage.setItem(TF.keys.refresh, refresh);
  if (user) localStorage.setItem(TF.keys.user, JSON.stringify(user));
};
TF.clearSession = () => {
  Object.values(TF.keys).forEach((k) => localStorage.removeItem(k));
};

TF.logout = async (message) => {
  try {
    if (TF.refreshToken()) {
      await fetch('/api/auth/logout/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh: TF.refreshToken() }),
      });
    }
  } catch { /* network hiccup – clear session anyway */ }
  TF.clearSession();
  if (message) sessionStorage.setItem('tf_flash', message);
  window.location.href = TF.pages.login;
};

/* -------------------------------------------------------- API client */
class ApiError extends Error {
  constructor(message, status, data) { super(message); this.status = status; this.data = data || {}; }
}

function extractError(data) {
  if (!data) return '';
  if (typeof data === 'string') return data;
  if (data.detail) return data.detail;
  const parts = [];
  for (const [key, value] of Object.entries(data)) {
    const msg = Array.isArray(value) ? value.join(' ') : String(value);
    parts.push(key !== 'detail' && key !== 'messages' ? `${key}: ${msg}` : msg);
  }
  return parts.join(' · ');
}

TF.tryRefresh = async () => {
  const refresh = TF.refreshToken();
  if (!refresh) return false;
  try {
    const res = await fetch('/api/auth/token/refresh/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh }),
    });
    if (!res.ok) return false;
    const data = await res.json();
    TF.setSession({ access: data.access, refresh: data.refresh || refresh });
    return true;
  } catch { return false; }
};

/**
 * TF.api('/projects/1/', { method: 'POST', body: {...} | FormData })
 * Adds Authorization header, handles 401 with one token-refresh retry.
 */
TF.api = async function api(path, opts = {}) {
  const headers = Object.assign({ 'X-Client-Id': TF.clientId }, opts.headers || {});
  const token = TF.access();
  if (token) headers.Authorization = 'Bearer ' + token;

  let body = opts.body;
  if (body !== undefined && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(body);
  }

  const res = await fetch('/api' + path, { method: opts.method || 'GET', headers, body });

  if (res.status === 401 && TF.refreshToken() && !opts._retried) {
    if (await TF.tryRefresh()) {
      return TF.api(path, Object.assign({}, opts, { _retried: true }));
    }
    TF.clearSession();
    if (document.body.dataset.auth === 'required') {
      sessionStorage.setItem('tf_flash', 'Your session expired. Please log in again.');
      window.location.href = TF.pages.login;
    }
    throw new ApiError('Unauthorized', 401);
  }

  let data = null;
  const type = res.headers.get('content-type') || '';
  if (type.includes('application/json')) data = await res.json();

  if (!res.ok) {
    throw new ApiError(extractError(data) || res.statusText || 'Request failed', res.status, data);
  }
  return data;
};

TF.paginate = (data) => (data && Array.isArray(data.results) ? data : { results: data || [], count: (data || []).length });

/* ------------------------------------------------------------ toasts */
TF.toast = (message, type = 'info', timeout = 4200) => {
  let container = document.querySelector('.toast-container');
  if (!container) {
    container = document.createElement('div');
    container.className = 'toast-container';
    document.body.appendChild(container);
  }
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.classList.add('leaving');
    setTimeout(() => el.remove(), 260);
  }, timeout);
};

/* -------------------------------------------------------- confirm box */
TF.confirm = ({ title = 'Are you sure?', message = '', confirmText = 'Delete', cancelText = 'Cancel', danger = true }) =>
  new Promise((resolve) => {
    const backdrop = document.createElement('div');
    backdrop.className = 'modal-backdrop open';
    backdrop.innerHTML = `
      <div class="modal" role="dialog" aria-modal="true">
        <div class="modal-head"><h3>${TF.escapeHtml(title)}</h3></div>
        <p class="text-muted" style="margin:0">${TF.escapeHtml(message)}</p>
        <div class="modal-foot">
          <button class="btn btn-outline" data-cancel>${cancelText}</button>
          <button class="btn ${danger ? 'btn-danger' : 'btn-primary'}" data-ok>${confirmText}</button>
        </div>
      </div>`;
    const done = (v) => { backdrop.remove(); resolve(v); };
    backdrop.querySelector('[data-ok]').addEventListener('click', () => done(true));
    backdrop.querySelector('[data-cancel]').addEventListener('click', () => done(false));
    backdrop.addEventListener('click', (e) => { if (e.target === backdrop) done(false); });
    document.body.appendChild(backdrop);
    backdrop.querySelector('[data-ok]').focus();
  });

/* ------------------------------------------------------------ modals */
TF.openModal = (id) => {
  const m = document.getElementById(id);
  if (!m) return;
  m.classList.add('open');
  const first = m.querySelector('input, select, textarea');
  if (first) setTimeout(() => first.focus(), 80);
};
TF.closeModal = (id) => {
  const m = document.getElementById(id);
  if (m) m.classList.remove('open');
};
document.addEventListener('click', (e) => {
  const backdrop = e.target.closest('.modal-backdrop');
  if (backdrop && e.target === backdrop) backdrop.classList.remove('open');
  const closeBtn = e.target.closest('[data-close-modal]');
  if (closeBtn) TF.closeModal(closeBtn.dataset.closeModal || closeBtn.closest('.modal-backdrop').id);
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    document.querySelectorAll('.modal-backdrop.open').forEach((m) => m.classList.remove('open'));
    document.querySelectorAll('.dropdown-menu.open').forEach((m) => m.classList.remove('open'));
  }
});

/* ------------------------------------------------------------ helpers */
TF.escapeHtml = (value) =>
  String(value == null ? '' : value).replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

TF.debounce = (fn, wait = 350) => {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), wait); };
};

const AVATAR_COLORS = ['#4f46e5', '#0891b2', '#059669', '#d97706', '#dc2626', '#7c3aed', '#db2777', '#2563eb'];
TF.avatar = (user, size = '') => {
  if (!user) return `<span class="avatar ${size}">?</span>`;
  const name = user.first_name ? `${user.first_name} ${user.last_name || ''}`.trim() : user.username;
  let hue = AVATAR_COLORS[0];
  if (user.id != null) hue = AVATAR_COLORS[user.id % AVATAR_COLORS.length];
  if (user.avatar) return `<img class="avatar ${size}" src="${TF.escapeHtml(user.avatar)}" alt="${TF.escapeHtml(user.username)}" title="${TF.escapeHtml(user.username)}">`;
  return `<span class="avatar ${size}" style="background:${hue}" title="${TF.escapeHtml(user.username)}">${TF.escapeHtml(user.initials || name.slice(0, 2).toUpperCase())}</span>`;
};
TF.avatarStack = (users) => `<span class="avatar-stack">${(users || []).slice(0, 4).map((u) => TF.avatar(u, 'avatar-sm')).join('')}</span>`;

TF.formatDate = (value) => {
  if (!value) return '—';
  const d = new Date(value.length === 10 ? value + 'T00:00:00' : value);
  return d.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
};
TF.formatDateShort = (value) => {
  if (!value) return '';
  const d = new Date(value.length === 10 ? value + 'T00:00:00' : value);
  return d.toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
};
TF.timeAgo = (value) => {
  if (!value) return '';
  const seconds = Math.floor((Date.now() - new Date(value).getTime()) / 1000);
  if (seconds < 60) return 'just now';
  const units = [['day', 86400], ['hour', 3600], ['minute', 60]];
  for (const [name, size] of units) {
    const n = Math.floor(seconds / size);
    if (n >= 1) return `${n} ${name}${n > 1 ? 's' : ''} ago`;
  }
  return 'just now';
};
TF.formatBytes = (n) => {
  if (n == null) return '';
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
};
TF.greeting = () => {
  const h = new Date().getHours();
  if (h < 12) return 'Good morning';
  if (h < 18) return 'Good afternoon';
  return 'Good evening';
};

TF.dueInfo = (task) => {
  if (!task.due_date) return null;
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const due = new Date(task.due_date + 'T00:00:00');
  const days = Math.round((due - today) / 86400000);
  if (task.is_overdue || (days < 0 && task.status !== 'completed'))
    return { cls: 'overdue-text', text: `Overdue · ${TF.formatDateShort(task.due_date)}` };
  if (days === 0) return { cls: 'soon-text', text: 'Due today' };
  if (days === 1) return { cls: 'soon-text', text: 'Due tomorrow' };
  if (days > 1 && days <= 7) return { cls: '', text: `Due in ${days} days` };
  return { cls: '', text: `Due ${TF.formatDateShort(task.due_date)}` };
};

/* -------------------------------------------------------------- icons */
const I = {
  dashboard: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/></svg>',
  projects: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
  bell: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/></svg>',
  user: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-6 8-6s8 2 8 6"/></svg>',
  logout: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5"/><path d="M21 12H9"/></svg>',
  plus: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
  search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/></svg>',
  menu: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 6h16M4 12h16M4 18h16"/></svg>',
  close: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6 6 18M6 6l12 12"/></svg>',
  edit: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>',
  trash: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>',
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>',
  clock: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/></svg>',
  message: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a8 8 0 0 1-8 8H4l2.5-2.5A8 8 0 1 1 21 12z"/></svg>',
  file: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>',
  kanban: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="4" width="5" height="16" rx="1.5"/><rect x="10" y="4" width="5" height="10" rx="1.5"/><rect x="17" y="4" width="4" height="13" rx="1.5"/></svg>',
  activity: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>',
  settings: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.87l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.7 1.7 0 0 0-1.87-.34 1.7 1.7 0 0 0-1 1.55V21a2 2 0 1 1-4 0v-.09a1.7 1.7 0 0 0-1-1.55 1.7 1.7 0 0 0-1.87.34l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.7 1.7 0 0 0 .34-1.87 1.7 1.7 0 0 0-1.55-1H3a2 2 0 1 1 0-4h.09a1.7 1.7 0 0 0 1.55-1 1.7 1.7 0 0 0-.34-1.87l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.7 1.7 0 0 0 1.87.34h.01a1.7 1.7 0 0 0 1-1.55V3a2 2 0 1 1 4 0v.09a1.7 1.7 0 0 0 1 1.55 1.7 1.7 0 0 0 1.87-.34l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.7 1.7 0 0 0-.34 1.87v.01a1.7 1.7 0 0 0 1.55 1H21a2 2 0 1 1 0 4h-.09a1.7 1.7 0 0 0-1.55 1z"/></svg>',
  users: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="8" r="3.5"/><path d="M2.5 21c0-3.5 3-5.5 6.5-5.5s6.5 2 6.5 5.5"/><circle cx="17.5" cy="9.5" r="2.5"/><path d="M19 15.6c2 .6 3.5 2 3.5 4.4"/></svg>',
  empty: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M9 15h6"/></svg>',
  pencil: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>',
  download: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5"/><path d="M12 15V3"/></svg>',
};
TF.icon = (name) => I[name] || '';

TF.emptyState = (icon, title, hint) => `
  <div class="empty-state">
    <div class="icon">${TF.icon(icon || 'empty')}</div>
    <h4>${TF.escapeHtml(title)}</h4>
    <p>${TF.escapeHtml(hint || '')}</p>
  </div>`;

TF.loadingBlock = (label = 'Loading…') => `<div class="loading-block"><div class="spinner"></div><p>${label}</p></div>`;

TF.priorityBadge = (priority, display) => `<span class="badge badge-${TF.escapeHtml(priority)}">${TF.escapeHtml(display || priority)}</span>`;
TF.statusPill = (status, display) => `<span class="pill pill-${TF.escapeHtml(status)}">${TF.escapeHtml(display || status)}</span>`;

TF.withLoading = async (btn, fn) => {
  if (btn) { btn.classList.add('loading'); btn.disabled = true; }
  try { return await fn(); }
  finally { if (btn) { btn.classList.remove('loading'); btn.disabled = false; } }
};

/* --------------------------------------------------------- app shell */
TF.renderShell = (pageKey, title, actionsHtml = '') => {
  const shell = document.getElementById('app-shell');
  if (!shell) return;
  const user = TF.user() || { username: 'You' };
  const navItems = [
    ['dashboard', 'dashboard', 'Dashboard'],
    ['projects', 'projects', 'Projects'],
    ['notifications', 'bell', 'Notifications'],
    ['profile', 'user', 'Profile'],
  ];
  shell.innerHTML = `
    <aside class="sidebar" id="sidebar">
      <a class="brand" href="${TF.pages.dashboard}">
        <span class="brand-logo">${TF.icon('kanban')}</span> TaskFlow
      </a>
      <nav class="sidebar-nav">
        ${navItems.map(([key, icon, label]) => `
          <a class="nav-link ${key === pageKey ? 'active' : ''}" href="${TF.pages[key]}">
            ${TF.icon(icon)}<span>${label}</span>
          </a>`).join('')}
      </nav>
      <div class="sidebar-footer">
        <div class="sidebar-user">
          ${TF.avatar(user)}
          <div class="who">
            <div class="name">${TF.escapeHtml(user.first_name ? `${user.first_name} ${user.last_name || ''}`.trim() : user.username)}</div>
            <div class="role">${TF.escapeHtml(user.email || '@' + user.username)}</div>
          </div>
        </div>
        <button class="btn sidebar-logout" id="sidebar-logout">${TF.icon('logout')} Log out</button>
      </div>
    </aside>
    <div class="sidebar-backdrop" id="sidebar-backdrop"></div>
    <div class="app-main">
      <header class="topbar">
        <button class="btn btn-ghost btn-icon menu-toggle-btn" id="menu-toggle" aria-label="Menu">${TF.icon('menu')}</button>
        <h1>${TF.escapeHtml(title)}</h1>
        <div class="topbar-actions">
          ${actionsHtml}
          <div class="dropdown" id="notif-dropdown">
            <button class="icon-btn" id="notif-bell" aria-label="Notifications">${TF.icon('bell')}
              <span class="badge-dot hidden" id="notif-count">0</span>
            </button>
            <div class="dropdown-menu" id="notif-menu">
              <div class="dropdown-head">
                Notifications
                <a href="${TF.pages.notifications}" style="font-size:.8rem">View all</a>
              </div>
              <div class="dropdown-body" id="notif-menu-body"></div>
            </div>
          </div>
          <div class="dropdown" id="user-dropdown">
            <button class="icon-btn" id="user-menu-btn" aria-label="Account">${TF.avatar(user, 'avatar-sm')}</button>
            <div class="dropdown-menu user-menu">
              <div class="dropdown-body">
                <a class="user-menu-item" href="${TF.pages.profile}">${TF.icon('user')} My profile</a>
                <button class="user-menu-item" id="user-menu-logout">${TF.icon('logout')} Log out</button>
              </div>
            </div>
          </div>
        </div>
      </header>
      <main class="app-content" id="page-content"></main>
    </div>`;

  document.getElementById('sidebar-logout').addEventListener('click', () => TF.logout());
  document.getElementById('user-menu-logout').addEventListener('click', () => TF.logout());

  const sidebar = document.getElementById('sidebar');
  const backdrop = document.getElementById('sidebar-backdrop');
  document.getElementById('menu-toggle').addEventListener('click', () => {
    sidebar.classList.toggle('open');
    backdrop.classList.toggle('show', sidebar.classList.contains('open'));
  });
  backdrop.addEventListener('click', () => { sidebar.classList.remove('open'); backdrop.classList.remove('show'); });

  // dropdown wiring
  const wireDropdown = (btnId, menuId) => {
    const btn = document.getElementById(btnId);
    const menu = document.getElementById(menuId);
    if (!btn || !menu) return;
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const open = menu.classList.contains('open');
      document.querySelectorAll('.dropdown-menu.open').forEach((m) => m.classList.remove('open'));
      if (!open) menu.classList.add('open');
    });
  };
  wireDropdown('notif-bell', 'notif-menu');
  wireDropdown('user-menu-btn', 'user-dropdown');
  document.addEventListener('click', (e) => {
    if (!e.target.closest('.dropdown')) {
      document.querySelectorAll('.dropdown-menu.open').forEach((m) => m.classList.remove('open'));
    }
  });

  // page modules that run before renderShell can now finish wiring the shell
  document.dispatchEvent(new CustomEvent('tf:shell-rendered'));
};

TF.setContent = (html) => {
  const el = document.getElementById('page-content');
  if (el) el.innerHTML = html;
};

TF.flashFromSession = () => {
  const msg = sessionStorage.getItem('tf_flash');
  if (msg) { sessionStorage.removeItem('tf_flash'); TF.toast(msg, 'info'); }
};

TF.readQuery = () => new URLSearchParams(window.location.search);

/* ------------------------------------------------------- auth guards */
document.addEventListener('DOMContentLoaded', () => {
  const body = document.body;
  const page = body.dataset.page || '';
  TF.flashFromSession();

  if (body.dataset.auth === 'required' && !TF.access()) {
    window.location.href = TF.pages.login + '?next=' + encodeURIComponent(
      window.location.pathname + window.location.search);
    return;
  }
  // logged-in users skip login/register pages
  if ((page === 'login' || page === 'register') && TF.access()) {
    window.location.href = TF.pages.dashboard;
    return;
  }
  // landing page: swap CTA for a dashboard link when already logged in
  const loggedIn = document.getElementById('cta-dashboard');
  if (loggedIn && TF.access()) loggedIn.classList.remove('hidden');
  const heroLogin = document.getElementById('hero-login');
  if (heroLogin && TF.access()) heroLogin.classList.add('hidden');
});
