/* ==========================================================================
 * TaskFlow – dashboard.js
 * Personal dashboard: welcome, stats, my tasks, deadlines, recent projects,
 * recent notifications + quick "new project" button (opens projects.js modal).
 * ========================================================================== */
'use strict';

const Dashboard = (() => {

  const statCard = (icon, bg, color, value, label) => `
    <div class="card stat-card">
      <div class="stat-icon" style="background:${bg};color:${color}">${TF.icon(icon)}</div>
      <div>
        <div class="stat-value">${value}</div>
        <div class="stat-label">${label}</div>
      </div>
    </div>`;

  const deadlineItem = (task) => {
    const due = new Date(task.due_date + 'T00:00:00');
    const overdue = task.is_overdue;
    const day = due.getDate();
    const month = due.toLocaleDateString(undefined, { month: 'short' });
    const badgeCls = overdue ? 'is-overdue' : (due - new Date() <= 3 * 86400000 ? 'is-soon' : '');
    const dueInfo = TF.dueInfo(task);
    return `
      <div class="deadline-item" data-id="${task.id}">
        <div class="deadline-badge ${badgeCls}">
          <span class="d">${day}</span><span class="m">${month}</span>
        </div>
        <div class="li-main">
          <div class="li-title">${TF.escapeHtml(task.title)}</div>
          <div class="li-sub">${TF.escapeHtml(task.project_name || '')} · ${TF.priorityBadge(task.priority, task.priority_display)}</div>
        </div>
        <span class="${dueInfo ? dueInfo.cls : ''}" style="font-size:.8rem">${dueInfo ? dueInfo.text : ''}</span>
      </div>`;
  };

  const myTaskRow = (task) => {
    const dueInfo = TF.dueInfo(task);
    return `
      <div class="list-item" data-id="${task.id}">
        ${TF.avatar(task.assignee, 'avatar-sm')}
        <div class="li-main">
          <div class="li-title">${TF.escapeHtml(task.title)}</div>
          <div class="li-sub">${TF.escapeHtml(task.project_name || '')}</div>
        </div>
        ${TF.statusPill(task.status, task.status_display)}
        ${TF.priorityBadge(task.priority, task.priority_display)}
        ${dueInfo ? `<span class="${dueInfo.cls}" style="font-size:.78rem;white-space:nowrap">${dueInfo.text}</span>` : ''}
      </div>`;
  };

  const projectCard = (p) => {
    const overdue = p.is_overdue;
    return `
      <div class="card card-hover project-card" data-id="${p.id}">
        <div class="card-top">
          <h4>${TF.escapeHtml(p.name)}</h4>
          ${TF.statusPill(p.status, p.status_display)}
        </div>
        <div class="desc">${TF.escapeHtml(p.description || 'No description yet.')}</div>
        <div class="progress"><div class="progress-bar" style="width:${p.progress}%"></div></div>
        <div class="progress-label">${p.progress}% complete · ${p.task_completed}/${p.task_total} tasks</div>
        <div class="meta">
          ${TF.avatarStack(p.members_preview || [])}
          <span class="due ${overdue ? 'overdue-text' : ''}">${TF.icon('clock')} ${p.due_date ? TF.formatDate(p.due_date) : 'No deadline'}</span>
        </div>
      </div>`;
  };

  const render = async () => {
    const content = document.getElementById('page-content');
    content.innerHTML = TF.loadingBlock('Loading your dashboard…');

    let data;
    try {
      data = await TF.api('/dashboard/');
    } catch (err) {
      content.innerHTML = TF.emptyState('dashboard', 'Could not load dashboard', err.message);
      return;
    }

    const user = data.user || TF.user() || { username: '' };
    const name = user.first_name ? user.first_name : user.username;
    const s = data.stats;

    content.innerHTML = `
      <div class="welcome-card">
        <div>
          <h2>${TF.greeting()}, ${TF.escapeHtml(name)} 👋</h2>
          <div class="welcome-date">${new Date().toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })} — here's what's happening across your projects.</div>
        </div>
        <div class="welcome-actions">
          <button class="btn" id="dash-new-project">${TF.icon('plus')} New project</button>
          <a class="btn btn-solid" href="${TF.pages.projects}">View projects</a>
        </div>
      </div>

      <div class="grid-stats section">
        ${statCard('projects', 'var(--primary-50)', 'var(--primary)', s.total_projects, 'Total projects')}
        ${statCard('kanban', 'var(--info-bg)', '#1d4ed8', s.active_projects, 'Active projects')}
        ${statCard('check', 'var(--success-bg)', '#047857', s.completed_projects, 'Completed projects')}
        ${statCard('clock', 'var(--warning-bg)', '#b45309', s.pending_tasks, 'Pending tasks')}
      </div>

      <div class="dashboard-grid">
        <div class="section">
          <div class="section-head">
            <h3>${TF.icon('check')} My tasks <span class="chip">${data.my_tasks.length}</span></h3>
            <a href="${TF.pages.projects}" style="font-size:.86rem;font-weight:600">Find more →</a>
          </div>
          ${data.my_tasks.length
            ? data.my_tasks.map(myTaskRow).join('')
            : TF.emptyState('check', 'No tasks assigned to you', 'When teammates assign you work, it shows up here.')}
        </div>

        <div class="section">
          <div class="section-head"><h3>${TF.icon('clock')} Upcoming deadlines</h3></div>
          <div class="card">
            ${data.upcoming_deadlines.length
              ? data.upcoming_deadlines.map(deadlineItem).join('')
              : '<p class="text-muted" style="margin:0">Nothing due in the next week. 🎉</p>'}
          </div>
        </div>
      </div>

      <div class="section">
        <div class="section-head">
          <h3>${TF.icon('projects')} Recently updated projects</h3>
          <a href="${TF.pages.projects}" style="font-size:.86rem;font-weight:600">All projects →</a>
        </div>
        ${data.recent_projects.length
          ? `<div class="grid-projects">${data.recent_projects.map(projectCard).join('')}</div>`
          : TF.emptyState('projects', 'No projects yet', 'Create your first project to start organizing work.')}
      </div>

      <div class="section">
        <div class="section-head"><h3>${TF.icon('bell')} Recent notifications</h3></div>
        <div class="card" style="padding:.4rem 1rem">
          ${data.recent_notifications.length
            ? data.recent_notifications.map((n) => `
              <div class="notif-item ${n.is_read ? '' : 'unread'}" data-task="${n.task ? n.task.id : ''}" data-project="${n.project ? n.project.id : ''}">
                <div class="notif-content">
                  <div class="msg">${TF.escapeHtml(n.message)}</div>
                  <div class="time">${TF.timeAgo(n.created_at)}</div>
                </div>
              </div>`).join('')
            : TF.emptyState('bell', 'No notifications', 'You are all caught up.')}
        </div>
      </div>`;

    // wire clicks
    content.querySelectorAll('.project-card').forEach((el) =>
      el.addEventListener('click', () =>
        window.location.href = `${TF.pages['project-details']}?id=${el.dataset.id}`));
    content.querySelectorAll('.deadline-item, .list-item').forEach((el) =>
      el.addEventListener('click', () =>
        window.location.href = `${TF.pages['task-details']}?id=${el.dataset.id}`));
    content.querySelectorAll('.notif-item').forEach((el) =>
      el.addEventListener('click', () => {
        const t = el.dataset.task, p = el.dataset.project;
        window.location.href = t ? `${TF.pages['task-details']}?id=${t}`
          : p ? `${TF.pages['project-details']}?id=${p}` : TF.pages.notifications;
      }));
    document.getElementById('dash-new-project').addEventListener('click', () => Projects.openModal());
  };

  document.addEventListener('DOMContentLoaded', () => {
    if (document.body.dataset.page !== 'dashboard') return;
    TF.renderShell('dashboard', 'Dashboard');
    render();
  });

  return { render };
})();
