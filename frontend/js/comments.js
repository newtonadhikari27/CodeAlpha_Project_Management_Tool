/* ==========================================================================
 * TaskFlow – comments.js
 * CommentSection.mount(container, taskId, projectId): list + composer,
 * inline edit/delete of own comments, real-time updates via
 * ws/projects/<project_id>/comments/.
 * ========================================================================== */
'use strict';

const CommentSection = (() => {

  const state = { taskId: null, projectId: null, comments: [] };

  const highlightMentions = (text) =>
    TF.escapeHtml(text).replace(/@([\w.-]+)/g, '<span class="mention">@$1</span>');

  const itemHtml = (c) => `
    <div class="comment-item" data-id="${c.id}">
      ${TF.avatar(c.user, 'avatar-md')}
      <div class="comment-body">
        <div class="comment-head">
          <span class="author">${TF.escapeHtml(c.user ? c.user.username : '')}</span>
          <span class="time">${TF.timeAgo(c.created_at)}</span>
          ${c.is_edited ? '<span class="edited">(edited)</span>' : ''}
        </div>
        <div class="comment-text">${highlightMentions(c.content)}</div>
        ${(c.can_edit || c.can_delete) ? `
          <div class="comment-actions">
            ${c.can_edit ? `<button data-edit="${c.id}">Edit</button>` : ''}
            ${c.can_delete ? `<button data-delete="${c.id}" class="danger">Delete</button>` : ''}
          </div>` : ''}
      </div>
    </div>`;

  const renderList = () => {
    const list = document.getElementById('comments-list');
    if (!list) return;
    list.innerHTML = state.comments.length
      ? state.comments.map(itemHtml).join('')
      : '<p class="text-muted">No comments yet — start the discussion!</p>';

    list.querySelectorAll('[data-edit]').forEach((btn) =>
      btn.addEventListener('click', () => startEdit(Number(btn.dataset.edit))));
    list.querySelectorAll('[data-delete]').forEach((btn) =>
      btn.addEventListener('click', async () => {
        const ok = await TF.confirm({ title: 'Delete comment?', message: 'This cannot be undone.' });
        if (!ok) return;
        try {
          await TF.api(`/comments/${btn.dataset.delete}/`, { method: 'DELETE' });
          state.comments = state.comments.filter((c) => c.id !== Number(btn.dataset.delete));
          renderList();
          TF.toast('Comment deleted.', 'success');
        } catch (err) {
          TF.toast(err.message, 'error');
        }
      }));
  };

  const startEdit = (id) => {
    const comment = state.comments.find((c) => c.id === id);
    const el = document.querySelector(`.comment-item[data-id="${id}"]`);
    if (!comment || !el) return;
    const body = el.querySelector('.comment-body');
    body.innerHTML = `
      <textarea class="input" rows="3">${TF.escapeHtml(comment.content)}</textarea>
      <div class="modal-foot" style="margin-top:.6rem">
        <button class="btn btn-outline btn-sm" data-cancel>Cancel</button>
        <button class="btn btn-primary btn-sm" data-save>Save</button>
      </div>`;
    body.querySelector('[data-cancel]').addEventListener('click', () => renderList());
    const textarea = body.querySelector('textarea');
    textarea.focus();
    body.querySelector('[data-save]').addEventListener('click', async () => {
      const content = textarea.value.trim();
      if (!content) return;
      try {
        const updated = await TF.api(`/comments/${id}/`, { method: 'PUT', body: { content } });
        const idx = state.comments.findIndex((c) => c.id === id);
        state.comments[idx] = updated;
        renderList();
        TF.toast('Comment updated.', 'success');
      } catch (err) {
        TF.toast(err.message, 'error');
      }
    });
  };

  const wireComposer = () => {
    const form = document.getElementById('comment-form');
    if (!form) return;
    const textarea = form.querySelector('textarea');
    const btn = form.querySelector('button[type="submit"]');
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const content = textarea.value.trim();
      if (!content) return;
      await TF.withLoading(btn, async () => {
        try {
          const created = await TF.api(`/tasks/${state.taskId}/comments/`, {
            method: 'POST', body: { content },
          });
          state.comments.push(created);
          renderList();
          textarea.value = '';
          textarea.style.height = 'auto';
        } catch (err) {
          TF.toast(err.message, 'error');
        }
      });
    });
    textarea.addEventListener('input', () => {
      textarea.style.height = 'auto';
      textarea.style.height = Math.min(textarea.scrollHeight, 180) + 'px';
    });
  };

  const connectSocket = () => {
    Sockets.connect(`comments-${state.projectId}`, `/ws/projects/${state.projectId}/comments/`);
    Sockets.on(`comments-${state.projectId}`, (data) => {
      if (data.type !== 'comment.event') return;
      if (data.client_id === TF.clientId) return; // own mutation already applied
      const { event, payload } = data;
      if (event === 'comment.created' && payload.task === state.taskId) {
        state.comments.push(payload);
        renderList();
      } else if (event === 'comment.updated' && payload.task === state.taskId) {
        const idx = state.comments.findIndex((c) => c.id === payload.id);
        if (idx >= 0) { state.comments[idx] = payload; renderList(); }
      } else if (event === 'comment.deleted' && payload.task === state.taskId) {
        state.comments = state.comments.filter((c) => c.id !== payload.id);
        renderList();
      }
    });
  };

  async function mount(container, taskId, projectId) {
    state.taskId = Number(taskId);
    state.projectId = Number(projectId);
    state.comments = [];

    container.innerHTML = `
      <div id="comments-list">${TF.loadingBlock('Loading comments…')}</div>
      <form id="comment-form" class="comment-composer">
        ${TF.avatar(TF.user(), 'avatar-md')}
        <div class="grow">
          <textarea class="input" rows="2" placeholder="Write a comment… use @username to mention someone"></textarea>
          <div class="mention-hint">Shift+Enter for a new line. Mentions notify teammates instantly.</div>
        </div>
        <button class="btn btn-primary btn-sm" type="submit">Send</button>
      </form>`;

    try {
      state.comments = await TF.api(`/tasks/${taskId}/comments/`);
    } catch (err) {
      container.querySelector('#comments-list').innerHTML =
        `<p class="text-danger">${TF.escapeHtml(err.message)}</p>`;
      return;
    }
    renderList();
    wireComposer();
    connectSocket();
  }

  return { mount };
})();
