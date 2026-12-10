/* ==========================================================================
 * TaskFlow – projects.js
 * - projects list page: search/filter, create/edit/delete
 * - project details page: overview, board tab (BoardApp), tasks, members,
 *   activity feed, settings
 * ========================================================================== */
'use strict';

const Projects = (() => {

  const STATUS_OPTIONS = [
    ['planning', 'Planning'], ['active', 'Active'], ['on_hold', 'On Hold'],
    ['completed', 'Completed'], ['archived', 'Archived'],
  ];

  /* =========================== shared create/edit modal =================== */
  const ensureModal = () => {
    if (document.getElementById('project-modal')) return;
    document.body.insertAdjacentHTML('beforeend', `
      <div class="modal-backdrop" id="project-modal">
        <div class="modal">
          <div class="modal-head">
            <h3 id="project-modal-title">New project</h3>
            <button class="modal-close" data-close-modal="project-modal">${TF.icon('close')}</button>
          </div>
          <form id="project-form">
            <input type="hidden" name="id" />
            <div class="form-group">
              <label>Project name <span class="req">*</span></label>
              <input class="input" name="name" placeholder="e.g. Website Redesign" maxlength="200" required />
              <div class="form-error"></div>
            </div>
            <div class="form-group">
              <label>Description</label>
              <textarea class="input" name="description" placeholder="What is this project about?"></textarea>
            </div>
            <div class="form-row">
              <div class="form-group">
                <label>Start date</label>
                <input class="input" type="date" name="start_date" />
              </div>
              <div class="form-group">
                <label>Deadline</label>
                <input class="input" type="date" name="due_date" />
                <div class="form-error"></div>
              </div>
            </div>
            <div class="form-group">
              <label>Status</label>
              <select class="input" name="status">
                ${STATUS_OPTIONS.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}
              </select>
            </div>
            <div class="modal-foot">
              <button type="button" class="btn btn-outline" data-close-modal="project-modal">Cancel</button>
              <button type="submit" class="btn btn-primary">Save project</button>
            </div>
          </form>
        </div>
      </div>`);

    document.getElementById('project-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const form = e.target;
      const id = form.id.value;
      const body = {
        name: form.name.value.trim(),
        description: form.description.value.trim(),
        status: form.status.value,
      };
      if (form.start_date.value) body.start_date = form.start_date.value;
      if (form.due_date.value) body.due_date = form.due_date.value;

      const btn = form.querySelector('button[type="submit"]');
      await TF.withLoading(btn, async () => {
        try {
          if (id) {
            const updated = await TF.api(`/projects/${id}/update/`, { method: 'PATCH', body });
            TF.toast('Project updated.', 'success');
            TF.closeModal('project-modal');
            document.dispatchEvent(new CustomEvent('project:updated', { detail: updated }));
          } else {
            const created = await TF.api('/projects/create/', { method: 'POST', body });
            TF.toast('Project created — default board ready!', 'success');
            TF.closeModal('project-modal');
            window.location.href = `${TF.pages['project-details']}?id=${created.id}`;
          }
        } catch (err) {
          TF.toast(err.message, 'error');
        }
      });
    });
  };

  const openModal = (project = null) => {
    ensureModal();
    const form = document.getElementById('project-form');
    document.getElementById('project-modal-title').textContent =
      project ? 'Edit project' : 'New project';
    form.id.value = project ? project.id : '';
    form.name.value = project ? project.name : '';
    form.description.value = project ? project.description : '';
    form.start_date.value = project && project.start_date ? project.start_date : '';
    form.due_date.value = project && project.due_date ? project.due_date : '';
    form.status.value = project ? project.status : 'active';
    TF.openModal('project-modal');
  };

  /* ============================== projects page ============================ */
  const state = { search: '', status: '' };

  const projectCardHtml = (p) => {
    const overdue = p.is_overdue;
    return `
      <div class="card card-hover project-card" data-id="${p.id}">
        <div class="card-top">
          <h4>${TF.escapeHtml(p.name)}</h4>
          ${TF.statusPill(p.status, p.status_display)}
        </div>
        <div class="desc">${TF.escapeHtml(p.description || 'No description yet.')}</div>
        <div class="progress"><div class="progress-bar" style="width:${p.progress}%"></div></div>
        <div class="progress-label">${p.progress}% complete · ${p.task_completed}/${p.task_total} tasks · ${p.member_count} member${p.member_count === 1 ? '' : 's'}</div>
        <div class="meta">
          <span class="flex" style="gap:.4rem">${TF.avatar(p.owner, 'avatar-sm')}
            <span>${TF.escapeHtml(p.owner ? p.owner.username : '')}</span></span>
          <span class="due ${overdue ? 'overdue-text' : ''}">${TF.icon('clock')} ${p.due_date ? TF.formatDate(p.due_date) : 'No deadline'}</span>
        </div>
      </div>`;
  };

  const loadList = async () => {
    const list = document.getElementById('projects-list');
    list.innerHTML = TF.loadingBlock('Loading projects…');
    try {
      const params = new URLSearchParams();
      if (state.search) params.set('search', state.search);
      if (state.status) params.set('status', state.status);
      const data = await TF.paginate(await TF.api(`/projects/?${params.toString()}`));
      if (!data.results.length) {
        list.innerHTML = state.search || state.status
          ? TF.emptyState('search', 'No matching projects', 'Try a different search or filter.')
          : TF.emptyState('projects', 'No projects yet', 'Create your first project — a Kanban board is set up automatically.');
        return;
      }
      list.innerHTML = `<div class="grid-projects">${data.results.map(projectCardHtml).join('')}</div>`;
      list.querySelectorAll('.project-card').forEach((el) =>
        el.addEventListener('click', () =>
          window.location.href = `${TF.pages['project-details']}?id=${el.dataset.id}`));
    } catch (err) {
      list.innerHTML = TF.emptyState('projects', 'Could not load projects', err.message);
    }
  };

  const initListPage = () => {
    TF.renderShell('projects', 'Projects', `
      <button class="btn btn-primary" id="new-project-btn">${TF.icon('plus')} New project</button>`);
    TF.setContent(`
      <div class="page-head">
        <div>
          <h2>Your projects</h2>
          <div class="subtitle">Group work, boards and progress in one place.</div>
        </div>
      </div>
      <div class="filter-row">
        <div class="search-box">
          ${TF.icon('search')}
          <input class="input" id="project-search" placeholder="Search projects…" />
        </div>
        <select class="input" id="project-status">
          <option value="">All statuses</option>
          ${STATUS_OPTIONS.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}
        </select>
      </div>
      <div id="projects-list"></div>`);

    document.getElementById('new-project-btn').addEventListener('click', () => openModal());
    document.getElementById('project-search').addEventListener('input',
      TF.debounce((e) => { state.search = e.target.value.trim(); loadList(); }, 300));
    document.getElementById('project-status').addEventListener('change',
      (e) => { state.status = e.target.value; loadList(); });

    loadList();
  };

  /* ========================= project details page ========================= */
  const detail = { id: null, project: null, tab: 'overview' };

  const tabBtn = (key, icon, label) =>
    `<button class="tab-btn ${detail.tab === key ? 'active' : ''}" data-tab="${key}">${TF.icon(icon)} ${label}</button>`;

  const loadDetail = async () => {
    TF.renderShell('project-details', 'Project', `
      <button class="btn btn-ghost btn-sm" id="back-to-projects">${TF.icon('projects')} All projects</button>
      <button class="btn btn-primary btn-sm" id="open-board-btn">${TF.icon('kanban')} Open board</button>`);
    const content = TF.setContent;
    content(TF.loadingBlock('Loading project…'));
    try {
      detail.project = await TF.api(`/projects/${detail.id}/`);
    } catch (err) {
      content(TF.emptyState('projects', 'Project unavailable', err.message));
      return;
    }
    const p = detail.project;
    document.querySelector('.topbar h1').textContent = p.name;
    renderTabs();
    renderTabBody();
  };

  const renderTabs = () => {
    TF.setContent(`
      <div class="page-head">
        <div>
          <h2>${TF.escapeHtml(detail.project.name)} ${TF.statusPill(detail.project.status, detail.project.status_display)}</h2>
          <div class="subtitle">Owner: ${TF.escapeHtml(detail.project.owner ? detail.project.owner.username : '')}
            · Deadline: <span class="${detail.project.is_overdue ? 'overdue-text' : ''}">${detail.project.due_date ? TF.formatDate(detail.project.due_date) : 'none'}</span></div>
        </div>
      </div>
      <div class="tab-bar" id="project-tabs">
        ${tabBtn('overview', 'dashboard', 'Overview')}
        ${tabBtn('board', 'kanban', 'Board')}
        ${tabBtn('tasks', 'check', 'Tasks')}
        ${tabBtn('members', 'users', 'Members')}
        ${tabBtn('activity', 'activity', 'Activity')}
        ${tabBtn('settings', 'settings', 'Settings')}
      </div>
      <div id="tab-body"></div>`);

    document.querySelectorAll('#project-tabs .tab-btn').forEach((btn) =>
      btn.addEventListener('click', () => {
        detail.tab = btn.dataset.tab;
        document.querySelectorAll('#project-tabs .tab-btn').forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
        renderTabBody();
      }));

    document.getElementById('back-to-projects').addEventListener('click',
      () => window.location.href = TF.pages.projects);
    document.getElementById('open-board-btn').addEventListener('click',
      () => window.location.href = `${TF.pages.board}?project=${detail.id}`);
  };

  const renderTabBody = () => {
    const body = document.getElementById('tab-body');
    ({ overview: renderOverview, board: renderBoard, tasks: renderTasks,
       members: renderMembers, activity: renderActivity, settings: renderSettings }[detail.tab] || renderOverview)(body);
  };

  /* ------------------------------------------------------------- overview */
  const renderOverview = (body) => {
    const p = detail.project;
    const stats = { total: p.task_total, completed: p.task_completed };
    body.innerHTML = `
      <div class="grid-2">
        <div class="card">
          <h3>About this project</h3>
          <p class="text-muted">${TF.escapeHtml(p.description || 'No description yet — add one from the Settings tab.')}</p>
          <div class="progress mt-2"><div class="progress-bar" style="width:${p.progress}%"></div></div>
          <div class="progress-label">${p.progress}% complete (${stats.completed}/${stats.total} tasks)</div>
          <div class="meta-grid mt-2">
            <div class="meta-item"><label>Start date</label><div>${TF.formatDate(p.start_date)}</div></div>
            <div class="meta-item"><label>Deadline</label><div class="${p.is_overdue ? 'overdue-text' : ''}">${TF.formatDate(p.due_date)}</div></div>
            <div class="meta-item"><label>Members</label><div>${p.members.length}</div></div>
            <div class="meta-item"><label>Status</label><div>${TF.statusPill(p.status, p.status_display)}</div></div>
          </div>
        </div>
        <div class="card">
          <h3>${TF.icon('users')} Team</h3>
          <div id="overview-members"></div>
        </div>
      </div>`;
    const membersEl = body.querySelector('#overview-members');
    membersEl.innerHTML = p.members.map((m) => `
      <div class="list-item">
        ${TF.avatar(m.user, 'avatar-sm')}
        <div class="li-main">
          <div class="li-title">${TF.escapeHtml(m.user.username)}</div>
          <div class="li-sub">${TF.escapeHtml(m.user.email || '')}</div>
        </div>
        <span class="chip">${TF.escapeHtml(m.role)}</span>
      </div>`).join('');
  };

  /* ---------------------------------------------------------------- board */
  const renderBoard = (body) => {
    body.innerHTML = `<div id="embedded-board"></div>`;
    BoardApp.mount(document.getElementById('embedded-board'), detail.id, { embedded: true });
  };

  /* ---------------------------------------------------------------- tasks */
  const renderTasks = (body) => {
    body.innerHTML = `
      <div class="filter-row">
        <div class="search-box">
          ${TF.icon('search')}
          <input class="input" id="task-search" placeholder="Search tasks…" />
        </div>
        <select class="input" id="task-filter-assignee"><option value="">Anyone</option><option value="me">Assigned to me</option><option value="unassigned">Unassigned</option></select>
        <select class="input" id="task-filter-priority">
          <option value="">Any priority</option>
          ${['urgent', 'high', 'medium', 'low'].map((v) => `<option value="${v}">${v[0].toUpperCase() + v.slice(1)}</option>`).join('')}
        </select>
        <select class="input" id="task-filter-status">
          <option value="">Any status</option>
          ${[['todo', 'To Do'], ['in_progress', 'In Progress'], ['review', 'Review'], ['completed', 'Completed']]
            .map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}
        </select>
        <select class="input" id="task-ordering">
          <option value="-created_at">Newest first</option>
          <option value="created_at">Oldest first</option>
          <option value="due_date">Due date ↑</option>
          <option value="-due_date">Due date ↓</option>
          <option value="-priority">Priority ↓</option>
        </select>
        <button class="btn btn-primary" id="new-task-btn">${TF.icon('plus')} New task</button>
      </div>
      <div id="project-tasks"></div>`;

    const load = async () => {
      const list = body.querySelector('#project-tasks');
      const params = new URLSearchParams();
      const search = body.querySelector('#task-search').value.trim();
      if (search) params.set('search', search);
      const assignee = body.querySelector('#task-filter-assignee').value;
      if (assignee) params.set('assignee', assignee);
      const priority = body.querySelector('#task-filter-priority').value;
      if (priority) params.set('priority', priority);
      const statusFilter = body.querySelector('#task-filter-status').value;
      if (statusFilter) params.set('status', statusFilter);
      params.set('ordering', body.querySelector('#task-ordering').value);

      list.innerHTML = TF.loadingBlock();
      try {
        const tasks = await TF.api(`/projects/${detail.id}/tasks/?${params.toString()}`);
        if (!Array.isArray(tasks) || !tasks.length) {
          list.innerHTML = TF.emptyState('check', 'No tasks found', 'Adjust the filters or create a task.');
          return;
        }
        list.innerHTML = tasks.map((t) => {
          const dueInfo = TF.dueInfo(t);
          return `
            <div class="list-item" data-id="${t.id}">
              ${TF.avatar(t.assignee, 'avatar-sm')}
              <div class="li-main">
                <div class="li-title">${TF.escapeHtml(t.title)}</div>
                <div class="li-sub">${TF.escapeHtml(t.board_name || '')} · ${t.comment_count} comments</div>
              </div>
              ${TF.statusPill(t.status, t.status_display)}
              ${TF.priorityBadge(t.priority, t.priority_display)}
              ${dueInfo ? `<span class="${dueInfo.cls}" style="font-size:.78rem;white-space:nowrap">${dueInfo.text}</span>` : ''}
            </div>`;
        }).join('');
        list.querySelectorAll('.list-item').forEach((el) =>
          el.addEventListener('click', () =>
            window.location.href = `${TF.pages['task-details']}?id=${el.dataset.id}`));
      } catch (err) {
        list.innerHTML = TF.emptyState('check', 'Could not load tasks', err.message);
      }
    };

    ['#task-search', '#task-filter-assignee', '#task-filter-priority', '#task-filter-status', '#task-ordering']
      .forEach((sel) => {
        const el = body.querySelector(sel);
        el.addEventListener(sel.includes('search') ? 'input' : 'change', TF.debounce(load, 250));
      });
    body.querySelector('#new-task-btn').addEventListener('click', () => BoardApp.openTaskModal(detail.id));

    load();
  };

  /* -------------------------------------------------------------- members */
  const renderMembers = (body) => {
    const p = detail.project;
    const myRole = p.my_role;
    const canManage = myRole === 'owner' || myRole === 'admin';
    body.innerHTML = `
      ${canManage ? `
        <div class="card mb-2">
          <h3>Invite a teammate</h3>
          <form id="invite-form" class="filter-row" style="align-items:flex-end">
            <div class="form-group grow" style="margin:0;min-width:200px">
              <label>Username or email</label>
              <input class="input" name="identifier" placeholder="e.g. mike or mike@taskflow.dev" required />
            </div>
            <div class="form-group" style="margin:0">
              <label>Role</label>
              <select class="input" name="role">
                <option value="member">Member</option>
                <option value="admin">Admin</option>
              </select>
            </div>
            <button class="btn btn-primary" type="submit">${TF.icon('plus')} Add member</button>
          </form>
          <div class="form-hint">They will get a notification right away.</div>
        </div>` : ''}

      <div class="card">
        <h3>${TF.icon('users')} Members (${p.members.length})</h3>
        <div id="members-list">
          ${p.members.map((m) => `
            <div class="list-item" data-user="${m.user.id}">
              ${TF.avatar(m.user, 'avatar-md')}
              <div class="li-main">
                <div class="li-title">${TF.escapeHtml(m.user.username)}
                  <span class="text-muted">(${TF.escapeHtml([m.user.first_name, m.user.last_name].filter(Boolean).join(' ') || '—')})</span></div>
                <div class="li-sub">${TF.escapeHtml(m.user.email || '')} · joined ${TF.formatDate(m.joined_at)}</div>
              </div>
              ${m.role === 'owner'
                ? '<span class="chip">Owner</span>'
                : (myRole === 'owner'
                  ? `<select class="input" data-role-select="${m.user.id}" style="width:auto">
                       <option value="admin" ${m.role === 'admin' ? 'selected' : ''}>Admin</option>
                       <option value="member" ${m.role === 'member' ? 'selected' : ''}>Member</option>
                     </select>`
                  : `<span class="chip">${TF.escapeHtml(m.role)}</span>`)}
              ${canManage && m.role !== 'owner'
                ? `<button class="btn btn-icon btn-ghost" data-remove="${m.user.id}" title="Remove member">${TF.icon('trash')}</button>`
                : ''}
            </div>`).join('')}
        </div>
      </div>`;

    const refresh = () => { loadDetail().catch(() => {}); };

    const inviteForm = body.querySelector('#invite-form');
    if (inviteForm) {
      inviteForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const btn = inviteForm.querySelector('button[type="submit"]');
        await TF.withLoading(btn, async () => {
          try {
            const identifier = inviteForm.identifier.value.trim();
            const payload = identifier.includes('@')
              ? { email: identifier } : { username: identifier };
            payload.role = inviteForm.role.value;
            await TF.api(`/projects/${detail.id}/members/add/`, { method: 'POST', body: payload });
            TF.toast('Member added to the project.', 'success');
            refresh();
          } catch (err) {
            TF.toast(err.message, 'error');
          }
        });
      });
    }

    body.querySelectorAll('[data-remove]').forEach((btn) =>
      btn.addEventListener('click', async () => {
        const userId = Number(btn.dataset.remove);
        const member = p.members.find((m) => m.user.id === userId);
        const ok = await TF.confirm({
          title: 'Remove member?',
          message: `${member ? member.user.username : 'This user'} will lose access to the project.`,
          confirmText: 'Remove',
        });
        if (!ok) return;
        try {
          await TF.api(`/projects/${detail.id}/members/${userId}/`, { method: 'DELETE' });
          TF.toast('Member removed.', 'success');
          refresh();
        } catch (err) {
          TF.toast(err.message, 'error');
        }
      }));

    body.querySelectorAll('[data-role-select]').forEach((sel) =>
      sel.addEventListener('change', async () => {
        try {
          await TF.api(`/projects/${detail.id}/members/${sel.dataset.roleSelect}/role/`,
            { method: 'PATCH', body: { role: sel.value } });
          TF.toast('Role updated.', 'success');
          refresh();
        } catch (err) {
          TF.toast(err.message, 'error');
          refresh();
        }
      }));
  };

  /* ------------------------------------------------------------- activity */
  const renderActivity = (body) => {
    body.innerHTML = `<div class="card"><h3>${TF.icon('activity')} Project activity</h3><div id="activity-feed"></div></div>`;
    ActivityFeed.mount(document.getElementById('activity-feed'), detail.id);
  };

  /* ------------------------------------------------------------- settings */
  const renderSettings = (body) => {
    const p = detail.project;
    const canEdit = p.my_role === 'owner' || p.my_role === 'admin';
    body.innerHTML = `
      <div class="card mb-2">
        <h3>Project settings</h3>
        ${canEdit ? `
          <form id="settings-form">
            <div class="form-group">
              <label>Project name</label>
              <input class="input" name="name" value="${TF.escapeHtml(p.name)}" required />
            </div>
            <div class="form-group">
              <label>Description</label>
              <textarea class="input" name="description">${TF.escapeHtml(p.description || '')}</textarea>
            </div>
            <div class="form-row-3">
              <div class="form-group">
                <label>Start date</label>
                <input class="input" type="date" name="start_date" value="${p.start_date || ''}" />
              </div>
              <div class="form-group">
                <label>Deadline</label>
                <input class="input" type="date" name="due_date" value="${p.due_date || ''}" />
              </div>
              <div class="form-group">
                <label>Status</label>
                <select class="input" name="status">
                  ${STATUS_OPTIONS.map(([v, l]) =>
                    `<option value="${v}" ${p.status === v ? 'selected' : ''}>${l}</option>`).join('')}
                </select>
              </div>
            </div>
            <button class="btn btn-primary" type="submit">Save changes</button>
          </form>` : `
          <p class="text-muted">Only the project owner and admins can change project settings.</p>`}
      </div>
      ${p.my_role === 'owner' ? `
        <div class="danger-zone">
          <h4>Danger zone</h4>
          <p class="text-muted">Deleting the project removes its boards, tasks, comments and attachments for everyone. This cannot be undone.</p>
          <button class="btn btn-danger" id="delete-project">${TF.icon('trash')} Delete project</button>
        </div>` : ''}`;

    const form = body.querySelector('#settings-form');
    if (form) {
      form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const btn = form.querySelector('button[type="submit"]');
        await TF.withLoading(btn, async () => {
          try {
            const payload = {
              name: form.name.value.trim(),
              description: form.description.value.trim(),
              status: form.status.value,
            };
            if (form.start_date.value) payload.start_date = form.start_date.value;
            if (form.due_date.value) payload.due_date = form.due_date.value;
            detail.project = await TF.api(`/projects/${detail.id}/update/`, { method: 'PATCH', body: payload });
            TF.toast('Settings saved.', 'success');
            document.querySelector('.topbar h1').textContent = detail.project.name;
          } catch (err) {
            TF.toast(err.message, 'error');
          }
        });
      });
    }

    const delBtn = body.querySelector('#delete-project');
    if (delBtn) {
      delBtn.addEventListener('click', async () => {
        const ok = await TF.confirm({
          title: 'Delete this project?',
          message: `"${p.name}" and everything in it will be permanently deleted.`,
          confirmText: 'Delete project',
        });
        if (!ok) return;
        try {
          await TF.api(`/projects/${detail.id}/delete/`, { method: 'DELETE' });
          TF.toast('Project deleted.', 'success');
          window.location.href = TF.pages.projects;
        } catch (err) {
          TF.toast(err.message, 'error');
        }
      });
    }
  };

  /* ----------------------------------------------------------------- init */
  const initList = () => {
    if (document.body.dataset.page !== 'projects') return false;
    initListPage();
    return true;
  };

  const initDetail = () => {
    if (document.body.dataset.page !== 'project-details') return false;
    const id = TF.readQuery().get('id');
    if (!id) {
      TF.renderShell('project-details', 'Project');
      TF.setContent(TF.emptyState('projects', 'No project selected',
        'Open a project from the Projects page.'));
      return true;
    }
    detail.id = Number(id);
    loadDetail().catch(() => {});
    return true;
  };

  document.addEventListener('DOMContentLoaded', () => {
    initList() || initDetail();
  });

  return { openModal };
})();
