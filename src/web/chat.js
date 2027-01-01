"use strict";

const el = (id) => document.getElementById(id);
const panels = document.querySelector(".panels");
const tabs = document.querySelectorAll(".rail-link[data-tab]");
const messageInput = el("message");
const authForm = el("auth-form");
const authPassword = el("password");

const tabDetails = {
    chats: { title: "Conversations", search: "Search conversations", empty: ["No conversations yet", "Add a friend to start a conversation."] },
    people: { title: "People", search: "Search usernames", empty: ["No other accounts yet", "Your friends will appear here after they register."] },
    requests: { title: "Friend requests", search: "Search requests", empty: ["No pending requests", "Incoming and sent requests appear here."] },
};
const avatarColors = [
    ["#efe9ff", "#5b40be"],
    ["#fce8e1", "#a03e2c"],
    ["#def4e9", "#22624c"],
    ["#e4edff", "#325298"],
    ["#fae7f3", "#8b3868"],
];

let users = [];
let relationships = [];
let activeUser = null;
let activeFriend = null;
let activeTab = "chats";
let loaded = false;
let refreshVersion = 0;
let messageVersion = 0;
let displayedList = "";
let displayedMessages = "";
let sending = false;
let toastTimeout;
let registering = false;
let authBusy = false;

function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
}

function person(id) {
    return users.find((user) => user.id === id);
}

function drawAvatar(element, user) {
    if (!user) {
        element.style.removeProperty("--avatar-bg");
        element.style.removeProperty("--avatar-fg");
        element.textContent = "?";
        return;
    }
    const [background, foreground] = avatarColors[user.id % avatarColors.length];
    element.style.setProperty("--avatar-bg", background);
    element.style.setProperty("--avatar-fg", foreground);
    element.textContent = user.username.split(/\s+/u).slice(0, 2)
        .map((part) => Array.from(part)[0]).join("").toLocaleUpperCase();
}

async function api(path, data, expectedUser = activeUser) {
    const headers = {};
    if (expectedUser) headers["X-Relay-User"] = String(expectedUser);
    const options = { cache: "no-store", headers };
    if (data !== undefined) {
        headers["Content-Type"] = "application/json";
        headers["X-Relay-Request"] = "1";
        options.method = "POST";
        options.body = JSON.stringify(data);
    }
    const response = await fetch(path, options);
    if (response.status === 204) return;
    const body = await response.json();
    if (!response.ok) {
        const detail = Array.isArray(body.detail) ? body.detail[0]?.msg : body.detail;
        throw Object.assign(new Error(detail || "The request could not be completed."), { status: response.status });
    }
    return body;
}

function notify(message) {
    const toast = el("toast");
    toast.textContent = message;
    toast.hidden = false;
    clearTimeout(toastTimeout);
    toastTimeout = setTimeout(() => { toast.hidden = true; }, 4300);
}

function setService(online) {
    const service = el("service");
    const state = online ? "online" : "offline";
    if (service.dataset.state === state) return;
    service.dataset.state = state;
    service.replaceChildren(node("span"), online ? "API connected" : "API unavailable");
}

function setTab(tab) {
    activeTab = tab;
    el("search").value = "";
    showThread(false);
    for (const link of tabs) {
        if (link.dataset.tab === tab) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
    }
    renderList();
}

function showThread(visible) {
    panels.classList.toggle("show-thread", visible);
    el("back").hidden = !visible;
}

function rowsForTab() {
    if (!activeUser) return [];
    const matched = new Map(relationships.map((request) => [
        request.sender_id === activeUser ? request.recipient_id : request.sender_id,
        request,
    ]));
    return users.filter(({ id }) => id !== activeUser).flatMap((user) => {
        const request = matched.get(user.id);
        if (activeTab === "chats" && !request?.accepted) return [];
        if (activeTab === "requests" && (!request || request.accepted)) return [];

        if (request?.accepted) return [{ user, detail: "Friend", action: "chat" }];
        if (request?.recipient_id === activeUser) return [{ user, detail: "Incoming request", action: "accept", request }];
        if (request) return [{ user, detail: "Request sent" }];
        return [{ user, action: "add" }];
    });
}

function listRow({ user, detail, action, request }) {
    const chat = action === "chat";
    const row = node(chat ? "button" : "div", "contact");
    const avatar = node("span", "avatar");
    avatar.setAttribute("aria-hidden", "true");
    drawAvatar(avatar, user);
    const text = node("span", "contact-text", user.username);
    if (detail) text.append(node("small", "contact-detail", detail));
    row.append(avatar, text);

    if (chat) {
        row.type = "button";
        row.dataset.active = String(user.id === activeFriend);
        if (user.id === activeFriend) row.setAttribute("aria-current", "true");
        row.addEventListener("click", () => selectFriend(user.id));
    } else if (action) {
        const button = node("button", "secondary", action === "add" ? "Add" : "Accept");
        button.type = "button";
        button.setAttribute("aria-label", action === "add" ? "Add " + user.username : "Accept request from " + user.username);
        button.addEventListener("click", () => changeRequest(button, action, user, request));
        row.append(button);
    }
    return row;
}

function renderList() {
    const incoming = relationships.filter((request) => request.recipient_id === activeUser && !request.accepted).length;
    const badge = el("rail-count");
    badge.hidden = incoming === 0;
    badge.textContent = incoming;
    const details = tabDetails[activeTab];
    const rows = rowsForTab();
    const search = el("search").value.trim().toLocaleLowerCase();
    const visible = rows.filter(({ user }) => user.username.toLocaleLowerCase().includes(search));
    const signature = JSON.stringify([activeUser, activeFriend, activeTab, loaded, search, rows]);
    if (signature === displayedList) return;
    displayedList = signature;

    el("contacts-title").textContent = details.title;
    el("search").placeholder = details.search;
    el("search").setAttribute("aria-label", details.search);
    el("list-count").textContent = rows.length;
    el("list-count").setAttribute("aria-label", rows.length + " " + details.title.toLowerCase());
    const list = el("contact-list");
    list.setAttribute("aria-busy", String(!loaded));
    if (visible.length) {
        list.replaceChildren(...visible.map(listRow));
        return;
    }
    let [title, hint] = details.empty;
    if (!loaded) [title, hint] = ["Loading people…", ""];
    else if (search) [title, hint] = ["No results", "Try searching for another name."];
    const empty = node("div", "list-empty");
    empty.append(node("strong", "", title), hint);
    list.replaceChildren(empty);
}

function setSession(user) {
    const id = user?.id ?? null;
    if (id === activeUser) return;
    refreshVersion++;
    activeUser = id;
    loaded = false;
    users = [];
    relationships = [];
    setTab("chats");
    selectFriend(null);
    el("toast").hidden = true;
    el("profile-name").textContent = user?.username ?? "";
    drawAvatar(el("profile-avatar"), user);
    el("auth-screen").hidden = Boolean(user);
    el("workspace").hidden = !user;
    el("rail").hidden = !user;
    if (!user) {
        setAuthMode(false);
        el("username").focus();
    }
}

function setAuthMode(createAccount) {
    registering = createAccount;
    el("auth-title").textContent = registering ? "Create your account" : "Sign in to Relay";
    el("auth-description").textContent = registering
        ? "Choose a username your friends can search for."
        : "Use your username and password to open your chats.";
    el("auth-submit").textContent = registering ? "Create account" : "Sign in";
    el("auth-switch-text").textContent = registering ? "Already have an account?" : "New to Relay?";
    el("auth-toggle").textContent = registering ? "Sign in instead" : "Create an account";
    el("auth-error").hidden = true;
    el("username-hint").hidden = !registering;
    el("password-hint").hidden = !registering;
    authForm.action = registering ? "/auth/register" : "/auth/login";
    authPassword.autocomplete = registering ? "new-password" : "current-password";
    authPassword.minLength = registering ? 15 : 0;
    authPassword.value = "";
}

function setComposer() {
    messageInput.disabled = !activeFriend;
    el("send").disabled = !activeFriend || sending || !messageInput.value.trim();
}

function configureWelcome(friend) {
    el("welcome-title").textContent = friend ? "Say hello to " + friend.username + "." : "Start a conversation";
    el("welcome-description").textContent = friend
        ? "Send the first message to start this conversation."
        : "Add a friend or open a conversation to start chatting.";
    el("welcome-action").hidden = Boolean(friend);
}

function selectFriend(id) {
    const friend = person(id);
    if (id !== activeFriend) {
        messageVersion++;
        activeFriend = id;
        messageInput.value = "";
        displayedMessages = "";
        el("messages").replaceChildren();
        el("messages").hidden = true;
        el("welcome").hidden = false;
    }
    showThread(Boolean(friend));
    el("conversation-title").textContent = friend?.username ?? "Your conversation";
    el("conversation-subtitle").textContent = friend ? "Direct message" : "Select a friend to get started";
    const avatar = el("conversation-avatar");
    drawAvatar(avatar, friend);
    if (!friend) avatar.replaceChildren(node("span", "icon icon-chat"));
    configureWelcome(friend);
    setComposer();
    renderList();
    loadMessages(true);
}

const timeFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

function renderMessages(messages, forceScroll) {
    const signature = JSON.stringify(messages);
    if (signature === displayedMessages) return;
    const thread = el("thread");
    const atBottom = thread.scrollHeight - thread.scrollTop - thread.clientHeight < 70;
    const firstRender = displayedMessages === "";
    displayedMessages = signature;
    const entries = messages.map((message) => {
        const row = node("div", "message-row");
        row.dataset.own = String(message.sender_id === activeUser);
        const timestamp = new Date(message.sent_at.replace(" ", "T") + "Z");
        const time = node("time", "message-time", timeFormat.format(timestamp));
        time.dateTime = timestamp.toISOString();
        row.append(node("p", "message-body", message.text), time);
        return row;
    });
    el("messages").replaceChildren(...entries);
    el("messages").hidden = entries.length === 0;
    el("welcome").hidden = entries.length > 0;
    if (firstRender || forceScroll || atBottom) thread.scrollTop = thread.scrollHeight;
}

async function loadMessages(forceScroll = false) {
    if (!activeFriend) return;
    const version = ++messageVersion;
    try {
        const messages = await api("/messages?friend_id=" + activeFriend);
        if (version === messageVersion) renderMessages(messages, forceScroll);
    } catch (error) {
        if (version === messageVersion && forceScroll) notify(error.message);
    }
}

async function refresh() {
    if (authBusy) return;
    let version = ++refreshVersion;
    try {
        const account = await api("/auth/me", undefined, null);
        if (version !== refreshVersion) return;
        setSession(account);
        version = refreshVersion;
        const [directory, requests] = await Promise.all([
            api("/users"), api("/friend-requests?include_all=true"),
        ]);
        if (version !== refreshVersion) return;
        users = directory;
        loaded = true;
        relationships = requests;
        const hasActiveFriend = requests.some((request) => request.accepted && (
            request.sender_id === activeFriend || request.recipient_id === activeFriend
        ));
        if (activeFriend && !hasActiveFriend) selectFriend(null);
        setService(true);
        renderList();
        loadMessages();
    } catch (error) {
        if (version !== refreshVersion) return;
        if (error.status === 401) {
            setSession(null);
            return;
        }
        loaded = true;
        setService(false);
        renderList();
    } finally {
        if (!authBusy) el("auth-submit").disabled = false;
    }
}

async function changeRequest(button, action, user, request) {
    button.disabled = true;
    const userId = activeUser;
    try {
        if (action === "add") {
            await api("/friend-requests", { recipient_id: user.id });
            notify("Friend request sent to " + user.username + ".");
        } else {
            await api("/friend-requests/" + request.id + "/accept", {});
            notify("You and " + user.username + " are now friends.");
        }
        await refresh();
        if (activeUser === userId && action === "accept") {
            setTab("chats");
            selectFriend(user.id);
        }
    } catch (error) {
        notify(error.message);
    } finally {
        button.disabled = false;
    }
}

authForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (authBusy) return;
    const errorMessage = el("auth-error");
    authBusy = true;
    refreshVersion++;
    el("auth-submit").disabled = true;
    el("auth-toggle").disabled = true;
    errorMessage.hidden = true;
    try {
        const user = await api(registering ? "/auth/register" : "/auth/login", {
            username: el("username").value.trim(), password: authPassword.value,
        }, null);
        authForm.reset();
        setSession(user);
    } catch (error) {
        errorMessage.textContent = error.message;
        errorMessage.hidden = false;
    } finally {
        authBusy = false;
        el("auth-submit").disabled = false;
        el("auth-toggle").disabled = false;
    }
    if (activeUser) refresh();
});

el("auth-toggle").addEventListener("click", () => {
    setAuthMode(!registering);
    el("username").focus();
});

el("logout").addEventListener("click", async () => {
    el("logout").disabled = true;
    authBusy = true;
    refreshVersion++;
    try {
        await api("/auth/logout", {});
        setSession(null);
    } catch (error) {
        if (error.status === 401) setSession(null);
        else notify(error.message);
    } finally {
        authBusy = false;
        el("logout").disabled = false;
    }
});

el("composer").addEventListener("submit", async (event) => {
    event.preventDefault();
    const draft = messageInput.value;
    const sender = activeUser;
    const recipient = activeFriend;
    if (!recipient || !draft.trim() || sending) return;

    sending = true;
    setComposer();
    try {
        await api("/messages", { recipient_id: recipient, text: draft });
        if (activeUser === sender && activeFriend === recipient) {
            if (messageInput.value === draft) messageInput.value = "";
            await loadMessages(true);
            messageInput.focus();
        }
    } catch (error) {
        notify(error.message);
    } finally {
        sending = false;
        setComposer();
    }
});

messageInput.addEventListener("input", setComposer);
messageInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        if (!el("send").disabled) el("composer").requestSubmit();
    }
});
el("search").addEventListener("input", renderList);
el("add-friend").addEventListener("click", () => setTab("people"));
el("welcome-action").addEventListener("click", () => setTab("people"));
el("back").addEventListener("click", () => showThread(false));
for (const button of document.querySelectorAll("[data-tab]")) {
    button.addEventListener("click", () => setTab(button.dataset.tab));
}

configureWelcome(null);
renderList();
refresh();
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
setInterval(() => { if (!document.hidden && activeUser) refresh(); }, 4000);
