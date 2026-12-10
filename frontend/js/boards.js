/* ==========================================================================
 * TaskFlow – boards.js
 * Kanban board: columns from the Board model, HTML5 drag & drop for cards,
 * task create/edit modal, assignee/priority filters, real-time updates via
 * ws/projects/<id>/board/. Also mounted inside project-details (Board tab).
 * ========================================================================== */
'use strict';

const BoardApp = (() => {

  const PRIORITIES = [['urgent', 'Urgent'], ['high', 'High'], ['medium', 'Medium'], ['low', 'Low']];

  const state = {
    projectId: null,
    boards: [],
    tasks: [],
    members: [],
    assigneeFilter: '',
    priorityFilter: '',
    clientId: () => TF.clientId,
  };

  /* ------------------------------------------------------------- fetching */
  const loadAll = async () => {
    const [boards, tasks, members] = await Promise.all([
      TF.api(`/projects/${state.projectId}/boards/`),
      TF.api(`/projects/${state.projectId}/tasks/?page_size=500`),
      TF.api(`/projects/${state.projectId}/members/`),
    ]);
    state.boards = boards;
    state.tasks = tasks.results || tasks;  // tasks endpoint paginates when page_size is set
    state.members = members.map((m) => m.user);
  };

  const filteredTasks = () =>
    state.tasks.filter((t) =>
      (!state.assigneeFilter
        || (state.assigneeFilter === 'me' ? t.assignee && t.assignee.id === (TF.user() || {}).id
          : state.assigneeFilter === 'unassigned' ? !t.assignee
          : t.assignee && t.assignee.username === state.assigneeFilter))
      && (!state.priorityFilter || t.priority === state.priorityFilter));

  /* ------------------------------------------------------------- rendering */
  const cardHtml = (t) => {
    const dueInfo = TF.dueInfo(t);
    const labels = (t.labels || []).map((l) => `<span class="tc-label">${TF.escapeHtml(l)}</span>`).join('');
    return `
      <div class="task-card ${t.status === 'completed' ? 'completed-card' : ''}"
           draggable="true" data-task-id="${t.id}" data-board="${t.board || ''}">
        <div class="tc-title">${TF.escapeHtml(t.title)}</div>
        <div class="tc-meta">
          <div class="tc-left">
            ${TF.priorityBadge(t.priority, t.priority_display)}
            ${labels}
          </div>
          ${t.assignee ? TF.avatar(t.assignee, 'avatar-sm') : ''}
        </div>
        <div class="tc-meta mt-1">
          <div class="tc-left">
            ${t.comment_count ? `<span class="tc-count">${TF.icon('message')} ${t.comment_count}</span>` : ''}
            ${t.attachment_count ? `<span class="tc-count">${TF.icon('file')} ${t.attachment_count}</span>` : ''}
            ${dueInfo ? `<span class="tc-due ${dueInfo.cls}">${TF.icon('clock')} ${dueInfo.text}</span>` : ''}
          </div>
        </div>
      </div>`;
  };

  const render = () => {
    const container = document.getElementById('board-container');
    if (!container) return;
    const visible = filteredTasks();
    const canManageColumns = currentRole() === 'owner' || currentRole() === 'admin';

    container.innerHTML = state.boards.map((b) => {
      const cards = visible.filter((t) => t.board === b.id)
        .sort((x, y) => (x.position || 0) - (y.position || 0));
      return `
        <section class="board-column" data-board-id="${b.id}" data-status-key="${b.status_key || ''}">
          <header class="column-head">
            <h4>${TF.escapeHtml(b.name)} <span class="column-count">${cards.length}</span></h4>
            <div class="column-actions">
              <button data-edit-board="${b.id}" title="Edit column" ${canManageColumns ? '' : 'class="hidden"'}>${TF.icon('edit')}</button>
              <button data-delete-board="${b.id}" title="Delete column" ${canManageColumns ? '' : 'class="hidden"'}>${TF.icon('trash')}</button>
            </div>
          </header>
          <div class="column-body" data-board-id="${b.id}">
            ${cards.length ? cards.map(cardHtml).join('') : '<div class="column-empty">Drop tasks here</div>'}
          </div>
          <button class="column-add-card" data-add-task="${b.id}">${TF.icon('plus')} Add task</button>
        </section>`;
    }).join('') + `
      <button class="column-add" id="add-column-btn">${TF.icon('plus')} Add column</button>`;

    wireCards();
    wireColumns();
  };

  const currentRole = () => state.project ? state.project.my_role : 'member';

  /* ------------------------------------------------------- drag and drop */
  const wireCards = () => {
    container().querySelectorAll('.task-card').forEach((card) => {
      card.addEventListener('dragstart', (e) => {
        e.dataTransfer.setData('text/plain', card.dataset.taskId);
        e.dataTransfer.effectAllowed = 'move';
        card.classList.add('dragging');
      });
      card.addEventListener('dragend', () => {
        card.classList.remove('dragging');
        container().querySelectorAll('.drop-placeholder').forEach((p) => p.classList.remove('drop-placeholder'));
      });
      card.addEventListener('click', (e) => {
        if (card.classList.contains('dragging')) return;
        window.location.href = `${TF.pages['task-details']}?id=${card.dataset.taskId}`;
      });
    });
  };

  const container = () => document.getElementById('board-container');

  const wireColumns = () => {
    const root = container();

    root.querySelectorAll('.column-body').forEach((body) => {
      body.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';
        const column = body.closest('.board-column');
        column.classList.add('drag-over');
        const dragging = root.querySelector('.dragging');
        if (!dragging) return;
        const after = insertionPoint(body, e.clientY);
        const placeholder = dragging.classList.contains('drop-placeholder') ? dragging : null;
        if (after == null) {
          if (body.lastElementChild !== dragging) body.appendChild(dragging);
        } else if (after !== dragging) {
          body.insertBefore(dragging, after);
        }
        if (placeholder) placeholder.classList.add('drop-placeholder');
      });
      body.addEventListener('dragleave', (e) => {
        const column = body.closest('.board-column');
        if (!column.contains(e.relatedTarget)) column.classList.remove('drag-over');
      });
      body.addEventListener('drop', async (e) => {
        e.preventDefault();
        const column = body.closest('.board-column');
        column.classList.remove('drag-over');
        const taskId = Number(e.dataTransfer.getData('text/plain'));
        const boardId = Number(column.dataset.boardId);
        const allCards = [...body.querySelectorAll('.task-card')];
        const dragging = root.querySelector('.dragging');
        const position = dragging ? Math.max(allCards.indexOf(dragging), 0) : allCards.length;
        const task = state.tasks.find((t) => t.id === taskId);
        if (!task) return;

        // optimistic update
        task.board = boardId;
        const board = state.boards.find((b) => b.id === boardId);
        if (board && board.status_key) task.status = board.status_key;
        task.position = position;

        try {
          await TF.api(`/tasks/${taskId}/status/`, {
            method: 'PATCH',
            body: { board: boardId, position },
          });
        } catch (err) {
          TF.toast(err.message, 'error');
          await reloadQuiet();
        }
        render();
      });
    });

    root.querySelectorAll('[data-add-task]').forEach((btn) =>
      btn.addEventListener('click', () => openTaskModal(state.projectId, Number(btn.dataset.addTask))));

    const addColumn = root.querySelector('#add-column-btn');
    if (addColumn) addColumn.addEventListener('click', openColumnModal);

    root.querySelectorAll('[data-edit-board]').forEach((btn) =>
      btn.addEventListener('click', () => {
        const board = state.boards.find((b) => b.id === Number(btn.dataset.editBoard));
        if (board) openColumnModal(board);
      }));

    root.querySelectorAll('[data-delete-board]').forEach((btn) =>
      btn.addEventListener('click', async () => {
        const board = state.boards.find((b) => b.id === Number(btn.dataset.deleteBoard));
        const ok = await TF.confirm({
          title: 'Delete column?',
          message: `Cards in "${board.name}" move to the first column automatically.`,
          confirmText: 'Delete column',
        });
        if (!ok) return;
        try {
          await TF.api(`/boards/${board.id}/delete/`, { method: 'DELETE' });
          TF.toast('Column deleted.', 'success');
        } catch (err) {
          TF.toast(err.message, 'error');
        }
      }));
  };

  const insertionPoint = (columnBody, y) => {
    const cards = [...columnBody.querySelectorAll('.task-card:not(.dragging)')];
    return cards.reduce((closest, card) => {
      const box = card.getBoundingClientRect();
      const offset = y - box.top - box.height / 2;
      if (offset < 0 && offset > closest.offset) return { offset, element: card };
      return closest;
    }, { offset: Number.NEGATIVE_INFINITY, element: null }).element;
  };

  /* ------------------------------------------------------------- realtime */
  const connectSocket = () => {
    Sockets.connect(`board-${state.projectId}`, `/ws/projects/${state.projectId}/board/`);
    Sockets.on(`board-${state.projectId}`, (data) => {
      if (data.type !== 'board.event') return;
      if (data.client_id === TF.clientId && ['task.created', 'task.updated', 'task.deleted'].includes(data.event)) {
        return; // own REST mutation already applied
      }
      handleEvent(data);
    });
  };

  const handleEvent = (data) => {
    const { event, payload } = data;
    if (event === 'task.created') {
      if (!state.tasks.some((t) => t.id === payload.id)) state.tasks.push(payload);
    } else if (event === 'task.updated') {
      const task = payload.task || payload;
      const idx = state.tasks.findIndex((t) => t.id === task.id);
      if (idx >= 0) state.tasks[idx] = Object.assign(state.tasks[idx], task);
      else state.tasks.push(task);
    } else if (event === 'task.deleted') {
      state.tasks = state.tasks.filter((t) => t.id !== payload.task_id);
    } else if (event === 'board.created') {
      state.boards.push(payload);
    } else if (event === 'board.updated') {
      const idx = state.boards.findIndex((b) => b.id === payload.id);
      if (idx >= 0) state.boards[idx] = payload;
    } else if (event === 'board.deleted') {
      state.boards = state.boards.filter((b) => b.id !== payload.board_id);
      reloadQuiet();
      return;
    } else if (event === 'tasks.refreshed' || event === 'project.updated') {
      reloadQuiet();
      return;
    }
    render();
  };

  const reloadQuiet = async () => {
    try { await loadAll(); render(); } catch { /* transient */ }
  };

  /* --------------------------------------------------------- task modals */
  const ensureTaskModal = () => {
    if (document.getElementById('task-modal')) return;
    document.body.insertAdjacentHTML('beforeend', `
      <div class="modal-backdrop" id="task-modal">
        <div class="modal modal-lg">
          <div class="modal-head">
            <h3 id="task-modal-title">New task</h3>
            <button class="modal-close" data-close-modal="task-modal">${TF.icon('close')}</button>
          </div>
          <form id="task-form">
            <input type="hidden" name="id" />
            <div class="form-group">
              <label>Title <span class="req">*</span></label>
              <input class="input" name="title" maxlength="200" placeholder="What needs to be done?" required />
              <div class="form-error"></div>
            </div>
            <div class="form-group">
              <label>Description</label>
              <textarea class="input" name="description" placeholder="Add details, links, acceptance criteria…"></textarea>
            </div>
            <div class="form-row">
              <div class="form-group">
                <label>Column</label>
                <select class="input" name="board"></select>
              </div>
              <div class="form-group">
                <label>Assignee</label>
                <select class="input" name="assignee"><option value="">Unassigned</option></select>
              </div>
            </div>
            <div class="form-row">
              <div class="form-group">
                <label>Priority</label>
                <select class="input" name="priority">
                  ${PRIORITIES.map(([v, l]) => `<option value="${v}" ${v === 'medium' ? 'selected' : ''}>${l}</option>`).join('')}
                </select>
              </div>
              <div class="form-group">
                <label>Labels <span class="text-muted" style="font-weight:400">(comma separated)</span></label>
                <input class="input" name="labels" placeholder="design, frontend" />
              </div>
            </div>
            <div class="form-row">
              <div class="form-group">
                <label>Start date</label>
                <input class="input" type="date" name="start_date" />
              </div>
              <div class="form-group">
                <label>Due date</label>
                <input class="input" type="date" name="due_date" />
                <div class="form-error"></div>
              </div>
            </div>
            <div class="modal-foot">
              <button type="button" class="btn btn-outline" data-close-modal="task-modal">Cancel</button>
              <button type="submit" class="btn btn-primary">Save task</button>
            </div>
          </form>
        </div>
      </div>`);

    document.getElementById('task-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const form = e.target;
      const id = form.id.value;
      const body = {
        title: form.title.value.trim(),
        description: form.description.value.trim(),
        board: Number(form.board.value) || undefined,
        assignee: form.assignee.value ? Number(form.assignee.value) : null,
        priority: form.priority.value,
        labels: form.labels.value.trim(),
      };
      if (form.start_date.value) body.start_date = form.start_date.value;
      if (form.due_date.value) body.due_date = form.due_date.value;

      const btn = form.querySelector('button[type="submit"]');
      await TF.withLoading(btn, async () => {
        try {
          if (id) {
            await TF.api(`/tasks/${id}/update/`, { method: 'PATCH', body });
            TF.toast('Task updated.', 'success');
          } else {
            await TF.api('/tasks/create/', {
              method: 'POST',
              body: Object.assign({ project: state.projectId }, body),
            });
            TF.toast('Task created.', 'success');
          }
          TF.closeModal('task-modal');
          await reloadQuiet();
        } catch (err) {
          TF.toast(err.message, 'error');
        }
      });
    });
  };

  const openTaskModal = async (projectId, boardId = null, task = null) => {
    ensureTaskModal();
    if (!task && Number(projectId) !== state.projectId) {
      state.projectId = Number(projectId);
    }
    // make sure columns/members are known even when opened outside the board
    if (!state.boards.length || !state.members.length) {
      try {
        const [boards, members] = await Promise.all([
          TF.api(`/projects/${state.projectId}/boards/`),
          TF.api(`/projects/${state.projectId}/members/`),
        ]);
        state.boards = boards;
        state.members = members.map((m) => m.user);
      } catch (err) {
        TF.toast(err.message, 'error');
        return;
      }
    }
    const form = document.getElementById('task-form');
    const boardSelect = form.board;
    const assigneeSelect = form.assignee;

    boardSelect.innerHTML = state.boards.map((b) =>
      `<option value="${b.id}">${TF.escapeHtml(b.name)}</option>`).join('');
    assigneeSelect.innerHTML = '<option value="">Unassigned</option>' +
      state.members.map((u) => `<option value="${u.id}">${TF.escapeHtml(u.username)}</option>`).join('');

    document.getElementById('task-modal-title').textContent = task ? 'Edit task' : 'New task';
    form.id.value = task ? task.id : '';
    form.title.value = task ? task.title : '';
    form.description.value = task && task.description ? task.description : '';
    form.priority.value = task ? task.priority : 'medium';
    form.labels.value = task && task.labels ? task.labels.join(', ') : '';
    form.start_date.value = task && task.start_date ? task.start_date : '';
    form.due_date.value = task && task.due_date ? task.due_date : '';
    if (task) {
      if (task.board) boardSelect.value = String(task.board);
      if (task.assignee) assigneeSelect.value = String(task.assignee.id);
    } else if (boardId) {
      boardSelect.value = String(boardId);
    }
    TF.openModal('task-modal');
  };

  /* ------------------------------------------------------- column modals */
  const ensureColumnModal = () => {
    if (document.getElementById('column-modal')) return;
    document.body.insertAdjacentHTML('beforeend', `
      <div class="modal-backdrop" id="column-modal">
        <div class="modal">
          <div class="modal-head">
            <h3 id="column-modal-title">Add column</h3>
            <button class="modal-close" data-close-modal="column-modal">${TF.icon('close')}</button>
          </div>
          <form id="column-form">
            <input type="hidden" name="id" />
            <div class="form-group">
              <label>Column name <span class="req">*</span></label>
              <input class="input" name="name" maxlength="100" placeholder="e.g. Backlog" required />
            </div>
            <div class="form-group">
              <label>Maps to task status</label>
              <select class="input" name="status_key">
                <option value="">None (custom column)</option>
                <option value="todo">To Do</option>
                <option value="in_progress">In Progress</option>
                <option value="review">Review</option>
                <option value="completed">Completed</option>
              </select>
              <div class="form-hint">Cards dropped here get this status (used for progress).</div>
            </div>
            <div class="modal-foot">
              <button type="button" class="btn btn-outline" data-close-modal="column-modal">Cancel</button>
              <button type="submit" class="btn btn-primary">Save column</button>
            </div>
          </form>
        </div>
      </div>`);

    document.getElementById('column-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const form = e.target;
      const id = form.id.value;
      const body = {
        name: form.name.value.trim(),
        status_key: form.status_key.value,
      };
      const btn = form.querySelector('button[type="submit"]');
      await TF.withLoading(btn, async () => {
        try {
          if (id) {
            await TF.api(`/boards/${id}/update/`, { method: 'PATCH', body });
            TF.toast('Column updated.', 'success');
          } else {
            await TF.api(`/projects/${state.projectId}/boards/create/`, { method: 'POST', body });
            TF.toast('Column added.', 'success');
          }
          TF.closeModal('column-modal');
          await reloadQuiet();
        } catch (err) {
          TF.toast(err.message, 'error');
        }
      });
    });
  };

  const openColumnModal = (board = null) => {
    ensureColumnModal();
    const form = document.getElementById('column-form');
    document.getElementById('column-modal-title').textContent = board ? 'Edit column' : 'Add column';
    form.id.value = board ? board.id : '';
    form.name.value = board ? board.name : '';
    form.status_key.value = board ? (board.status_key || '') : '';
    TF.openModal('column-modal');
  };

  /* ---------------------------------------------------------------- mount */
  async function mount(hostEl, projectId, { embedded = false } = {}) {
    state.projectId = Number(projectId);
    hostEl.innerHTML = `
      <div class="board-toolbar">
        <div class="filter-row">
          <select class="input" id="board-filter-assignee">
            <option value="">All assignees</option>
            <option value="me">Assigned to me</option>
            <option value="unassigned">Unassigned</option>
            ${state.members.map((u) => `<option value="${TF.escapeHtml(u.username)}">${TF.escapeHtml(u.username)}</option>`).join('')}
          </select>
          <select class="input" id="board-filter-priority">
            <option value="">All priorities</option>
            ${PRIORITIES.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}
          </select>
          <span class="grow"></span>
          <button class="btn btn-primary" id="board-new-task">${TF.icon('plus')} New task</button>
        </div>
      </div>
      <div class="board-container" id="board-container">${TF.loadingBlock('Loading board…')}</div>`;

    try {
      await loadAll();
      state.project = await TF.api(`/projects/${state.projectId}/`);
      render();
      connectSocket();
    } catch (err) {
      hostEl.querySelector('#board-container').innerHTML =
        TF.emptyState('kanban', 'Could not load the board', err.message);
      return;
    }

    // refresh the assignee filter now that members are known
    const assigneeSelect = hostEl.querySelector('#board-filter-assignee');
    const chosen = assigneeSelect.value;
    assigneeSelect.innerHTML = `
      <option value="">All assignees</option>
      <option value="me">Assigned to me</option>
      <option value="unassigned">Unassigned</option>
      ${state.members.map((u) => `<option value="${TF.escapeHtml(u.username)}">${TF.escapeHtml(u.username)}</option>`).join('')}`;
    if ([...assigneeSelect.options].some((o) => o.value === chosen)) assigneeSelect.value = chosen;

    hostEl.querySelector('#board-filter-assignee').addEventListener('change', (e) => {
      state.assigneeFilter = e.target.value; render();
    });
    hostEl.querySelector('#board-filter-priority').addEventListener('change', (e) => {
      state.priorityFilter = e.target.value; render();
    });
    hostEl.querySelector('#board-new-task').addEventListener('click', () => openTaskModal(state.projectId));
  }

  const initPage = () => {
    if (document.body.dataset.page !== 'board') return;
    const projectId = TF.readQuery().get('project');
    if (!projectId) {
      TF.renderShell('projects', 'Board');
      TF.setContent(TF.emptyState('kanban', 'No project selected',
        'Open a board from a project page or the Projects list.'));
      return;
    }
    TF.renderShell('board', 'Project board', `
      <a class="btn btn-ghost btn-sm" href="${TF.pages['project-details']}?id=${projectId}">${TF.icon('settings')} Project details</a>`);
    mount(document.getElementById('page-content'), projectId);
  };

  document.addEventListener('DOMContentLoaded', initPage);

  return { mount, openTaskModal, reloadQuiet };
})();
