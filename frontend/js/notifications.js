/* ==========================================================================
 * TaskFlow – notifications.js
 * Real-time notifications: topbar bell + dropdown (every app page) and the
 * full notifications page. Connects to ws/notifications/ on app pages.
 * ========================================================================== */
'use strict';

const Notifications = (() => {

  const TYPE_ICONS = {
    task_assigned: { icon: 'check', cls: 't-assigned' },
    task_updated: { icon: 'edit', cls: 't-status' },
    task_status_changed: { icon: 'kanban', cls: 't-status' },
    comment_added: { icon: 'message', cls: 't-comment' },
    mention: { icon: 'message', cls: 't-mention' },
    project_added: { icon: 'users', cls: 't-project' },
    project_removed: { icon: 'users', cls: 't-project' },
    project_updated: { icon: 'projects', cls: 't-project' },
    deadline: { icon: 'clock', cls: 't-deadline' },
  };

  const itemHtml = (n) => {
    const meta = TYPE_ICONS[n.notification_type] || { icon: 'bell', cls: 't-status' };
    return `
      <div class="notif-item ${n.is_read ? '' : 'unread'}" data-id="${n.id}"
           data-task="${n.task ? n.task.id : ''}" data-project="${n.project ? n.project.id : ''}">
        <div class="notif-icon ${meta.cls}">${TF.icon(meta.icon)}</div>
        <div class="notif-content">
          <div class="msg">${TF.escapeHtml(n.message)}</div>
          <div class="time">${TF.timeAgo(n.created_at)}${n.sender ? ' · ' + TF.escapeHtml(n.sender.username) : ''}</div>
        </div>
      </div>`;
  };

  const linkFor = (n) => {
    if (n.task) return `${TF.pages['task-details']}?id=${n.task.id}`;
    if (n.project) return `${TF.pages['project-details']}?id=${n.project.id}`;
    return TF.pages.notifications;
  };

  /* ------------------------------------------------- bell on every page */
  let bellInitialized = false;

  const updateBadge = (count) => {
    const badge = document.getElementById('notif-count');
    if (!badge) return;
    badge.textContent = count > 99 ? '99+' : String(count);
    badge.classList.toggle('hidden', count === 0);
  };

  const refreshCount = async () => {
    try {
      const data = await TF.api('/notifications/unread-count/');
      updateBadge(data.unread);
    } catch { /* ignore (public pages) */ }
  };

  const initBell = () => {
    if (bellInitialized) return;
    const bell = document.getElementById('notif-bell');
    const body = document.getElementById('notif-menu-body');
    if (!bell || !body) return;
    bellInitialized = true;

    refreshCount();

    bell.addEventListener('click', async () => {
      if (!document.getElementById('notif-menu').classList.contains('open')) return;
      body.innerHTML = `<div class="loading-block" style="padding:1.4rem"><div class="spinner"></div></div>`;
      try {
        const data = await TF.api('/notifications/');
        const items = data.results || [];
        if (!items.length) {
          body.innerHTML = TF.emptyState('bell', 'All caught up!', 'You have no notifications yet.');
          return;
        }
        body.innerHTML = items.slice(0, 8).map(itemHtml).join('');
        body.querySelectorAll('.notif-item').forEach((el) => {
          el.addEventListener('click', async () => {
            const id = Number(el.dataset.id);
            try { await TF.api(`/notifications/${id}/read/`, { method: 'PUT', body: {} }); } catch { /* ok */ }
            updateBadge(0);
            refreshCount();
            const n = items.find((x) => x.id === id);
            window.location.href = linkFor(n || {});
          });
        });
      } catch (err) {
        body.innerHTML = TF.emptyState('bell', 'Could not load', err.message);
      }
    });

    // real-time via ws/notifications/
    if (TF.access()) {
      Sockets.connect('notifications', '/ws/notifications/');
      Sockets.on('notifications', (data) => {
        if (data.type === 'notification.state') {
          updateBadge(data.unread);
        } else if (data.type === 'notification.event' && data.payload) {
          refreshCount();
          TF.toast(data.payload.message, 'info');
        }
      });
    }
  };

  /* -------------------------------------------------- notifications page */
  const initPage = () => {
    if (document.body.dataset.page !== 'notifications') return;
    TF.renderShell('notifications', 'Notifications');
    TF.setContent(`
      <div class="page-head">
        <div>
          <h2>Notifications</h2>
          <div class="subtitle">Assignments, comments, mentions, deadlines and invitations.</div>
        </div>
        <div class="flex">
          <button class="btn btn-outline btn-sm" id="filter-all">All</button>
          <button class="btn btn-ghost btn-sm" id="filter-unread">Unread</button>
          <button class="btn btn-primary btn-sm" id="mark-all-read">Mark all as read</button>
        </div>
      </div>
      <div class="card" id="notifications-list" style="padding: .4rem 1rem"></div>`);
    const list = document.getElementById('notifications-list');

    const render = async (onlyUnread = false) => {
      list.innerHTML = TF.loadingBlock();
      try {
        const data = await TF.api(`/notifications/${onlyUnread ? '?unread=1' : ''}`);
        const items = data.results || [];
        if (!items.length) {
          list.innerHTML = TF.emptyState('bell', 'No notifications here',
            onlyUnread ? 'You have read everything — nice work!' : 'Invite teammates or get assigned to tasks to see updates here.');
          return;
        }
        list.innerHTML = items.map(itemHtml).join('');
        list.querySelectorAll('.notif-item').forEach((el) => {
          el.addEventListener('click', async () => {
            const id = Number(el.dataset.id);
            const n = items.find((x) => x.id === id);
            if (n && !n.is_read) {
              try { await TF.api(`/notifications/${id}/read/`, { method: 'PUT', body: {} }); } catch { /* ok */ }
              refreshCount();
            }
            window.location.href = linkFor(n || {});
          });
        });
      } catch (err) {
        list.innerHTML = TF.emptyState('bell', 'Error', err.message);
      }
    };

    document.getElementById('mark-all-read').addEventListener('click', async () => {
      const btn = document.getElementById('mark-all-read');
      await TF.withLoading(btn, async () => {
        await TF.api('/notifications/mark-all-read/', { method: 'POST', body: {} });
        TF.toast('All notifications marked as read.', 'success');
        refreshCount();
        render(document.getElementById('filter-unread').classList.contains('active'));
      });
    });

    const unreadBtn = document.getElementById('filter-unread');
    const allBtn = document.getElementById('filter-all');
    unreadBtn.addEventListener('click', () => {
      unreadBtn.classList.add('active'); allBtn.classList.remove('active'); render(true);
    });
    allBtn.addEventListener('click', () => {
      allBtn.classList.add('active'); unreadBtn.classList.remove('active'); render(false);
    });

    render();

    Sockets.on('notifications', (data) => {
      if (data.type === 'notification.event') {
        refreshCount();
        if (allBtn.classList.contains('active')) render(false);
      }
    });
  };

  const init = () => {
    if (document.body.dataset.auth === 'required') {
      initBell();
      // pages whose shell is rendered by their own page script (or slightly
      // later) finish wiring the bell once renderShell completes
      document.addEventListener('tf:shell-rendered', initBell);
    }
    initPage();
  };

  document.addEventListener('DOMContentLoaded', init);
  return { init, refreshCount, updateBadge };
})();
