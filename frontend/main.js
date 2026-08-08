function showMsg(text, type) {
    const el = document.getElementById("msg");
    if (!el) return;
    el.textContent = text;
    el.className = "msg " + type + " show";
}


const loginForm = document.getElementById("login-form");

if (loginForm) {
    loginForm.addEventListener("submit", async function(e) {
        e.preventDefault();

        const username = document.getElementById("username").value.trim();
        const password = document.getElementById("password").value;

        if (!username || !password) {
            showMsg("Please fill in all fields.", "error");
            return;
        }

        const res = await fetch("/api/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username, password })
        });

        const data = await res.json();

        if (res.ok) {
            if (data.requires_2fa) {
                showMsg("2FA required. Redirecting...", "info");
                setTimeout(() => window.location.href = data.redirect, 800);
            } else {
                showMsg("Login successful! Redirecting...", "success");
                setTimeout(() => window.location.href = data.redirect, 800);
            }
        } else {
            showMsg(data.error, "error");
        }
    });
}


const registerForm = document.getElementById("register-form");

if (registerForm) {
    registerForm.addEventListener("submit", async function(e) {
        e.preventDefault();

        const username = document.getElementById("username").value.trim();
        const email = document.getElementById("email").value.trim();
        const password = document.getElementById("password").value;
        const confirm = document.getElementById("confirm").value;

        if (!username || !email || !password || !confirm) {
            showMsg("Please fill in all fields.", "error");
            return;
        }

        if (password !== confirm) {
            showMsg("Passwords do not match.", "error");
            return;
        }

        if (password.length < 8) {
            showMsg("Password must be at least 8 characters.", "error");
            return;
        }

        const res = await fetch("/api/register", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username, email, password })
        });

        const data = await res.json();

        if (res.ok) {
            showMsg("Account created! Redirecting to login...", "success");
            setTimeout(() => window.location.href = "/", 1200);
        } else {
            showMsg(data.error, "error");
        }
    });
}


const logoutBtn = document.getElementById("logout-btn");

if (logoutBtn) {

    async function loadUser() {
        const res = await fetch("/api/me");

        if (res.status === 401) {
            window.location.href = "/";
            return;
        }

        const user = await res.json();

        document.getElementById("username").textContent = user.username;
        document.getElementById("email").textContent = user.email;

        const statusEl = document.getElementById("2fa-status");

        if (user.totp_enabled) {
            statusEl.innerHTML = '<span class="badge-on">Enabled</span>';
            document.getElementById("enable-section").style.display = "none";
            document.getElementById("disable-section").style.display = "block";
        } else {
            statusEl.innerHTML = '<span class="badge-off">Disabled</span>';
            document.getElementById("enable-section").style.display = "block";
            document.getElementById("disable-section").style.display = "none";
        }
    }

    loadUser();

    logoutBtn.addEventListener("click", async () => {
        await fetch("/api/logout", { method: "POST" });
        window.location.href = "/";
    });

    document.getElementById("enable-btn").addEventListener("click", () => {
        window.location.href = "/setup-2fa";
    });

    document.getElementById("disable-btn").addEventListener("click", async () => {
        if (!confirm("Are you sure you want to disable 2FA?")) return;

        const res = await fetch("/api/2fa/disable", { method: "POST" });
        const data = await res.json();

        if (res.ok) {
            showMsg("2FA disabled.", "success");
            loadUser();
        } else {
            showMsg(data.error, "error");
        }
    });
}


const confirmBtn = document.getElementById("confirm-btn");

if (confirmBtn) {

    async function loadQR() {
        const res = await fetch("/api/2fa/setup");
        if (res.status === 401) { window.location.href = "/"; return; }

        const data = await res.json();
        document.getElementById("qr-img").src = data.qr;
        document.getElementById("secret-text").textContent = data.secret;
    }

    loadQR();

    confirmBtn.addEventListener("click", async () => {
        const token = document.getElementById("token").value.trim();

        if (!token || token.length !== 6) {
            showMsg("Please enter the 6-digit code from your app.", "error");
            return;
        }

        const res = await fetch("/api/2fa/confirm", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ token })
        });

        const data = await res.json();

        if (res.ok) {
            showMsg("2FA enabled! Redirecting...", "success");
            setTimeout(() => window.location.href = "/dashboard", 1200);
        } else {
            showMsg(data.error, "error");
        }
    });
}


const verifyBtn = document.getElementById("verify-btn");

if (verifyBtn) {

    verifyBtn.addEventListener("click", async () => {
        const token = document.getElementById("token").value.trim();

        if (!token || token.length !== 6) {
            showMsg("Please enter the 6-digit code.", "error");
            return;
        }

        const res = await fetch("/api/2fa/verify", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ token })
        });

        const data = await res.json();

        if (res.ok) {
            showMsg("Verified! Redirecting...", "success");
            setTimeout(() => window.location.href = data.redirect, 800);
        } else {
            showMsg(data.error, "error");
        }
    });

    document.getElementById("token").addEventListener("keydown", (e) => {
        if (e.key === "Enter") verifyBtn.click();
    });
}
