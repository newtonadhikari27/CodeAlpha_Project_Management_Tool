/* ==========================================================================
 * TaskFlow – activity.js
 * Project activity timeline component (ActivityFeed.mount) with optional
 * real-time updates via ws/projects/<id>/activity/.
 * ========================================================================== */
'use strict';

const ActivityFeed = (() => {

  const ACTION_ICONS = {
    project_created: 'projects',
    project_updated: 'settings',
    member_added: 'users',
    member_removed: 'users',
    member_role_changed: 'users',
    board_created: 'kanban',
    board_updated: 'kanban',
    board_deleted: 'kanban',
    task_created: 'check',
    task_updated: 'edit',
    task_assigned: 'user',
    task_status_changed: 'kanban',
    task_deleted: 'trash',
    comment_added: 'message',
    attachment_added: 'file',
  };

  const itemHtml = (a) => `
    <div class="timeline-item" data-id="${a.id}">
      <div class="t-head">
        ${TF.avatar(a.user, 'avatar-sm')}
        <b>${TF.escapeHtml(a.user ? a.user.username : 'Someone')}</b>
        <span class="t-time">${TF.timeAgo(a.created_at)}</span>
      </div>
      <div class="t-desc">${TF.escapeHtml(a.description)}</div>
    </div>`;

  async function mount(container, projectId, { live = true, pageSize = 30 } = {}) {
    if (!container) return;
    container.innerHTML = TF.loadingBlock('Loading activity…');

    const load = async () => {
      try {
        const data = await TF.api(`/projects/${projectId}/activity/?page_size=${pageSize}`);
        const items = data.results || [];
        if (!items.length) {
          container.innerHTML = TF.emptyState('activity', 'No activity yet',
            'Project events (tasks, members, comments) will appear here.');
          return;
        }
        container.innerHTML = `<div class="timeline">${items.map(itemHtml).join('')}</div>`;
      } catch (err) {
        container.innerHTML = TF.emptyState('activity', 'Could not load activity', err.message);
      }
    };

    await load();

    if (live) {
      Sockets.connect(`activity-${projectId}`, `/ws/projects/${projectId}/activity/`);
      Sockets.on(`activity-${projectId}`, (data) => {
        if (data.type !== 'activity.event' || !data.payload) return;
        const empty = container.querySelector('.empty-state');
        if (empty) container.innerHTML = '<div class="timeline"></div>';
        const timeline = container.querySelector('.timeline');
        if (timeline) {
          timeline.insertAdjacentHTML('afterbegin', itemHtml(data.payload));
          while (timeline.children.length > pageSize) timeline.lastElementChild.remove();
        }
      });
    }
  }

  return { mount };
})();
