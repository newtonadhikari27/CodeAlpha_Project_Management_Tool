/* ==========================================================================
 * TaskFlow – auth.js
 * Login / registration pages + profile management & password change
 * (profile page reuses this module).
 * ========================================================================== */
'use strict';

const Auth = (() => {

  const setAlert = (el, message) => {
    if (!el) return;
    el.textContent = message || '';
    el.classList.toggle('show', Boolean(message));
  };

  const fieldError = (form, name, message) => {
    const input = form.querySelector(`[name="${name}"]`);
    const hint = input && input.parentElement.querySelector('.form-error');
    if (hint) hint.textContent = message || '';
  };

  const handleApiError = (form, err) => {
    if (err.data && typeof err.data === 'object') {
      let firstField = null;
      for (const [key, value] of Object.entries(err.data)) {
        if (form.querySelector(`[name="${key}"]`)) {
          fieldError(form, key, Array.isArray(value) ? value.join(' ') : String(value));
          if (!firstField) firstField = key;
        }
      }
      if (!firstField) setAlert(form.querySelector('.auth-alert'), err.message);
    } else {
      setAlert(form.querySelector('.auth-alert'), err.message || 'Something went wrong.');
    }
  };

  /* --------------------------------------------------------------- login */
  const initLogin = () => {
    const form = document.getElementById('login-form');
    if (!form) return;
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      setAlert(form.querySelector('.auth-alert'), '');
      const btn = form.querySelector('button[type="submit"]');
      await TF.withLoading(btn, async () => {
        try {
          const data = await TF.api('/auth/login/', {
            method: 'POST',
            body: {
              username: form.username.value.trim(),
              password: form.password.value,
            },
          });
          TF.setSession({ access: data.access, refresh: data.refresh, user: data.user });
          const next = new URLSearchParams(window.location.search).get('next');
          window.location.href = next && next.startsWith('/') ? next : TF.pages.dashboard;
        } catch (err) {
          setAlert(form.querySelector('.auth-alert'), err.message || 'Login failed.');
        }
      });
    });
  };

  /* ------------------------------------------------------------ register */
  const initRegister = () => {
    const form = document.getElementById('register-form');
    if (!form) return;
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      setAlert(form.querySelector('.auth-alert'), '');
      form.querySelectorAll('.form-error').forEach((el) => (el.textContent = ''));

      const password = form.password.value;
      const password2 = form.password2.value;
      if (password !== password2) {
        fieldError(form, 'password2', 'Passwords do not match.');
        return;
      }

      const btn = form.querySelector('button[type="submit"]');
      await TF.withLoading(btn, async () => {
        try {
          const data = await TF.api('/auth/register/', {
            method: 'POST',
            body: {
              username: form.username.value.trim(),
              email: form.email.value.trim(),
              first_name: form.first_name.value.trim(),
              last_name: form.last_name.value.trim(),
              password,
              password2,
            },
          });
          TF.setSession({ access: data.access, refresh: data.refresh, user: data.user });
          TF.toast('Welcome to TaskFlow!', 'success');
          window.location.href = TF.pages.dashboard;
        } catch (err) {
          handleApiError(form, err);
        }
      });
    });
  };

  /* ------------------------------------------------------------- profile */
  const initProfile = () => {
    const avatarForm = document.getElementById('profile-form');
    const passwordForm = document.getElementById('password-form');
    if (!avatarForm) return; // not the profile page

    const stats = { projects: null, tasks: null };

    const render = (user) => {
      document.getElementById('profile-avatar-slot').innerHTML = TF.avatar(user, 'avatar-lg');
      document.getElementById('profile-username').textContent = '@' + user.username;
      avatarForm.email.value = user.email || '';
      avatarForm.first_name.value = user.first_name || '';
      avatarForm.last_name.value = user.last_name || '';
      avatarForm.bio.value = user.bio || '';
    };

    (async () => {
      const user = await TF.api('/auth/profile/');
      TF.setSession({ user });
      render(user);

      // small stats strip (projects + assigned tasks)
      const [dash, tasks] = await Promise.all([
        TF.api('/dashboard/'),
        TF.api('/dashboard/my-tasks/'),
      ]);
      document.getElementById('profile-stats').innerHTML = `
        <div class="card stat-card">
          <div class="stat-icon" style="background:var(--primary-50);color:var(--primary)">${TF.icon('projects')}</div>
          <div><div class="stat-value">${dash.stats.total_projects}</div>
          <div class="stat-label">Projects</div></div>
        </div>
        <div class="card stat-card">
          <div class="stat-icon" style="background:var(--info-bg);color:#1d4ed8">${TF.icon('check')}</div>
          <div><div class="stat-value">${dash.stats.pending_tasks}</div>
          <div class="stat-label">Pending tasks</div></div>
        </div>
        <div class="card stat-card">
          <div class="stat-icon" style="background:var(--success-bg);color:#047857">${TF.icon('kanban')}</div>
          <div><div class="stat-value">${tasks.count}</div>
          <div class="stat-label">Assigned to you</div></div>
        </div>`;
    })().catch((err) => TF.toast(err.message, 'error'));

    avatarForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = avatarForm.querySelector('button[type="submit"]');
      await TF.withLoading(btn, async () => {
        try {
          const form = new FormData();
          form.append('email', avatarForm.email.value.trim());
          form.append('first_name', avatarForm.first_name.value.trim());
          form.append('last_name', avatarForm.last_name.value.trim());
          form.append('bio', avatarForm.bio.value.trim());
          const file = avatarForm.avatar.files[0];
          if (file) form.append('avatar', file);

          const user = await TF.api('/auth/profile/update/', { method: 'PATCH', body: form });
          TF.setSession({ user });
          render(user);
          TF.toast('Profile updated.', 'success');
        } catch (err) {
          TF.toast(err.message, 'error');
        }
      });
    });

    if (passwordForm) {
      passwordForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const btn = passwordForm.querySelector('button[type="submit"]');
        await TF.withLoading(btn, async () => {
          try {
            await TF.api('/auth/password/change/', {
              method: 'POST',
              body: {
                old_password: passwordForm.old_password.value,
                new_password: passwordForm.new_password.value,
              },
            });
            passwordForm.reset();
            TF.toast('Password changed successfully.', 'success');
          } catch (err) {
            TF.toast(err.message, 'error');
          }
        });
      });
    }
  };

  const init = () => {
    initLogin();
    initRegister();
    initProfile();
  };

  document.addEventListener('DOMContentLoaded', init);
  return { init };
})();
