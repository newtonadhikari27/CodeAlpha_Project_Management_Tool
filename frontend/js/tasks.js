/* ==========================================================================
 * TaskFlow – tasks.js
 * Task-details page: editable fields (status/priority/assignee/dates/labels),
 * description, attachments (upload/list/delete), links to comments section.
 * Real-time updates via the project board socket.
 * ========================================================================== */
'use strict';

const TaskPage = (() => {

  const state = { task: null, members: [], boards: [] };
  const canEdit = () => state.task && state.task.can_edit;

  const assigneeOptions = () => ['<option value="">Unassigned</option>']
    .concat(state.members.map((m) =>
      `<option value="${m.id}" ${state.task.assignee && state.task.assignee.id === m.id ? 'selected' : ''}>${TF.escapeHtml(m.username)}</option>`))
    .join('');

  const render = async () => {
    const t = state.task;
    const dueInfo = TF.dueInfo(t);
    const editable = canEdit();

    TF.setContent(`
      <div class="page-head">
        <div class="task-detail-head">
          <div style="flex:1;min-width:240px">
            <h2 id="task-title-text">${TF.escapeHtml(t.title)}</h2>
            <div class="subtitle">In project:
              <a href="${TF.pages['project-details']}?id=${t.project}">${TF.escapeHtml(t.project_name || '')}</a>
              · Column: ${TF.escapeHtml(t.board_name || '—')}</div>
          </div>
          <div class="flex">
            ${TF.statusPill(t.status, t.status_display)}
            ${TF.priorityBadge(t.priority, t.priority_display)}
          </div>
          <div class="flex">
            <a class="btn btn-ghost btn-sm" href="${TF.pages.board}?project=${t.project}">${TF.icon('kanban')} Board</a>
            <button class="btn btn-ghost btn-sm" id="edit-task-btn" ${editable ? '' : 'class="hidden"'}>${TF.icon('edit')} Edit</button>
            <button class="btn btn-danger btn-sm" id="delete-task-btn" ${t.can_delete ? '' : 'hidden'}>${TF.icon('trash')} Delete</button>
          </div>
        </div>
      </div>

      <div class="card mb-2">
        <div class="meta-grid">
          <div class="meta-item">
            <label>Status</label>
            <select class="input" id="t-status" ${editable ? '' : 'disabled'}>
              ${[['todo', 'To Do'], ['in_progress', 'In Progress'], ['review', 'Review'], ['completed', 'Completed']]
                .map(([v, l]) => `<option value="${v}" ${t.status === v ? 'selected' : ''}>${l}</option>`).join('')}
            </select>
          </div>
          <div class="meta-item">
            <label>Priority</label>
            <select class="input" id="t-priority" ${editable ? '' : 'disabled'}>
              ${[['urgent', 'Urgent'], ['high', 'High'], ['medium', 'Medium'], ['low', 'Low']]
                .map(([v, l]) => `<option value="${v}" ${t.priority === v ? 'selected' : ''}>${l}</option>`).join('')}
            </select>
          </div>
          <div class="meta-item">
            <label>Assignee</label>
            <select class="input" id="t-assignee" ${editable ? '' : 'disabled'}>${assigneeOptions()}</select>
          </div>
          <div class="meta-item">
            <label>Due date</label>
            <input class="input" type="date" id="t-due" value="${t.due_date || ''}" ${editable ? '' : 'disabled'} />
          </div>
          <div class="meta-item">
            <label>Start date</label>
            <input class="input" type="date" id="t-start" value="${t.start_date || ''}" ${editable ? '' : 'disabled'} />
          </div>
          <div class="meta-item">
            <label>Labels</label>
            <input class="input" id="t-labels" value="${TF.escapeHtml((t.labels || []).join(', '))}" ${editable ? '' : 'disabled'} />
          </div>
        </div>
        ${dueInfo ? `<p class="mt-1 ${dueInfo.cls}" style="font-size:.86rem">${TF.icon('clock')} ${dueInfo.text}</p>` : ''}
        <p class="form-hint mt-1">Created by ${TF.escapeHtml(t.creator ? t.creator.username : '')} ·
          ${TF.timeAgo(t.created_at)} · updated ${TF.timeAgo(t.updated_at)}</p>
      </div>

      <div class="card mb-2">
        <h3>Description</h3>
        <p id="task-description" class="text-muted" style="white-space:pre-wrap">${TF.escapeHtml(t.description || 'No description yet.')}</p>
      </div>

      <div class="card mb-2">
        <div class="section-head">
          <h3>${TF.icon('file')} Attachments <span class="chip">${(t.attachment_count || 0)}</span></h3>
          <input type="file" id="attachment-input" class="hidden" />
          <button class="btn btn-outline btn-sm" id="upload-attachment-btn" ${editable ? '' : 'hidden'}>${TF.icon('plus')} Attach file</button>
        </div>
        <div id="attachments-list"></div>
      </div>

      <div class="card">
        <h3>${TF.icon('message')} Comments & discussion</h3>
        <div id="comments-root"></div>
      </div>`);

    renderAttachments();
    CommentSection.mount(document.getElementById('comments-root'), t.id, t.project);

    wireFieldHandlers();
    wireAttachmentHandlers();
  };

  /* ---------------------------------------------------- field handlers */
  const wireFieldHandlers = () => {
    const t = state.task;
    const saveField = (fn) => fn().catch((err) => { TF.toast(err.message, 'error'); loadTask(); });

    const statusSel = document.getElementById('t-status');
    statusSel.addEventListener('change', () => saveField(async () => {
      state.task = await TF.api(`/tasks/${t.id}/status/`, {
        method: 'PATCH', body: { status: statusSel.value },
      });
      TF.toast('Status updated.', 'success');
      render();
    }));

    document.getElementById('t-priority').addEventListener('change', (e) => saveField(async () => {
      state.task = await TF.api(`/tasks/${t.id}/update/`, {
        method: 'PATCH', body: { priority: e.target.value },
      });
      TF.toast('Priority updated.', 'success');
      render();
    }));

    document.getElementById('t-assignee').addEventListener('change', (e) => saveField(async () => {
      state.task = await TF.api(`/tasks/${t.id}/assign/`, {
        method: 'PATCH', body: { assignee: e.target.value ? Number(e.target.value) : null },
      });
      TF.toast('Assignee updated.', 'success');
      render();
    }));

    document.getElementById('t-due').addEventListener('change', (e) => saveField(async () => {
      state.task = await TF.api(`/tasks/${t.id}/update/`, {
        method: 'PATCH', body: { due_date: e.target.value || null },
      });
      TF.toast('Due date updated.', 'success');
      render();
    }));

    document.getElementById('t-start').addEventListener('change', (e) => saveField(async () => {
      state.task = await TF.api(`/tasks/${t.id}/update/`, {
        method: 'PATCH', body: { start_date: e.target.value || null },
      });
      TF.toast('Start date updated.', 'success');
      render();
    }));

    document.getElementById('t-labels').addEventListener('change', (e) => saveField(async () => {
      state.task = await TF.api(`/tasks/${t.id}/update/`, {
        method: 'PATCH', body: { labels: e.target.value.trim() },
      });
      TF.toast('Labels updated.', 'success');
      render();
    }));

    const editBtn = document.getElementById('edit-task-btn');
    if (editBtn) editBtn.addEventListener('click', () => BoardApp.openTaskModal(state.task.project, null, state.task));

    const delBtn = document.getElementById('delete-task-btn');
    if (delBtn) delBtn.addEventListener('click', async () => {
      const ok = await TF.confirm({
        title: 'Delete task?',
        message: `"${state.task.title}" and its comments/attachments will be removed.`,
        confirmText: 'Delete task',
      });
      if (!ok) return;
      try {
        await TF.api(`/tasks/${state.task.id}/delete/`, { method: 'DELETE' });
        TF.toast('Task deleted.', 'success');
        window.location.href = `${TF.pages.board}?project=${state.task.project}`;
      } catch (err) {
        TF.toast(err.message, 'error');
      }
    });
  };

  /* -------------------------------------------------------- attachments */
  const renderAttachments = async () => {
    const list = document.getElementById('attachments-list');
    try {
      const items = await TF.api(`/tasks/${state.task.id}/attachments/`);
      list.innerHTML = items.length ? items.map((a) => `
        <div class="attachment-item">
          <div class="file-icon">${TF.icon('file')}</div>
          <div class="li-main">
            <a class="a-name" href="${TF.escapeHtml(a.file)}" target="_blank" rel="noopener">${TF.escapeHtml(a.file_name)}</a>
            <div class="a-meta">${TF.formatBytes(a.file_size)} · ${TF.escapeHtml(a.uploaded_by ? a.uploaded_by.username : '')} · ${TF.timeAgo(a.uploaded_at)}</div>
          </div>
          <a class="btn btn-icon btn-ghost" href="${TF.escapeHtml(a.file)}" download title="Download">${TF.icon('download')}</a>
          ${a.uploaded_by && TF.user() && a.uploaded_by.id === TF.user().id ? `
            <button class="btn btn-icon btn-ghost" data-del-attachment="${a.id}" title="Delete">${TF.icon('trash')}</button>` : ''}
        </div>`).join('')
        : '<p class="text-muted" style="margin:0">No attachments yet.</p>';

      list.querySelectorAll('[data-del-attachment]').forEach((btn) =>
        btn.addEventListener('click', async () => {
          const ok = await TF.confirm({ title: 'Delete attachment?', message: 'This cannot be undone.' });
          if (!ok) return;
          try {
            await TF.api(`/attachments/${btn.dataset.delAttachment}/`, { method: 'DELETE' });
            TF.toast('Attachment deleted.', 'success');
            loadTask();
          } catch (err) {
            TF.toast(err.message, 'error');
          }
        }));
    } catch (err) {
      list.innerHTML = `<p class="text-danger">${TF.escapeHtml(err.message)}</p>`;
    }
  };

  const wireAttachmentHandlers = () => {
    const input = document.getElementById('attachment-input');
    const btn = document.getElementById('upload-attachment-btn');
    if (!input || !btn) return;
    btn.addEventListener('click', () => input.click());
    input.addEventListener('change', async () => {
      const file = input.files[0];
      if (!file) return;
      await TF.withLoading(btn, async () => {
        try {
          const form = new FormData();
          form.append('file', file);
          await TF.api(`/tasks/${state.task.id}/attachments/`, { method: 'POST', body: form });
          TF.toast('File attached.', 'success');
          loadTask();
        } catch (err) {
          TF.toast(err.message, 'error');
        }
      });
      input.value = '';
    });
  };

  /* ------------------------------------------------------------- loading */
  const loadTask = async () => {
    const id = TF.readQuery().get('id');
    if (!id) {
      TF.renderShell('task-details', 'Task');
      TF.setContent(TF.emptyState('check', 'No task selected', 'Open a task from a board.'));
      return;
    }
    TF.renderShell('task-details', 'Task details');
    TF.setContent(TF.loadingBlock('Loading task…'));

    try {
      state.task = await TF.api(`/tasks/${id}/`);
      const [members, boards, project] = await Promise.all([
        TF.api(`/projects/${state.task.project}/members/`),
        TF.api(`/projects/${state.task.project}/boards/`),
        TF.api(`/projects/${state.task.project}/`),
      ]);
      state.members = members.map((m) => m.user);
      state.boards = boards;
      document.querySelector('.topbar h1').textContent = state.task.title;
      render();
    } catch (err) {
      TF.setContent(TF.emptyState('check', 'Task unavailable', err.message));
      return;
    }

    // live updates from other users (skip own REST echoes via client id)
    Sockets.connect(`board-${state.task.project}`, `/ws/projects/${state.task.project}/board/`);
    Sockets.on(`board-${state.task.project}`, (data) => {
      if (data.type !== 'board.event' || !state.task) return;
      if (data.event === 'task.updated' && data.client_id !== TF.clientId) {
        const updated = data.payload.task || data.payload;
        if (updated.id === state.task.id) {
          loadTask();
          TF.toast(`"${updated.title}" was updated by a teammate.`, 'info', 2500);
        }
      }
      if (data.event === 'task.deleted' && data.payload.task_id === state.task.id) {
        TF.toast('This task was deleted by a teammate.', 'info');
        window.location.href = `${TF.pages.board}?project=${state.task.project}`;
      }
    });
  };

  document.addEventListener('DOMContentLoaded', () => {
    if (document.body.dataset.page !== 'task-details') return;
    loadTask();
  });

  return { loadTask };
})();
