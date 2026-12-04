document.addEventListener("DOMContentLoaded", async () => {

    const apiBaseUrl = "http://127.0.0.1:8000";
    const chat = document.getElementById("chat");
    const input = document.getElementById("query");
    const btn = document.getElementById("askBtn");

    function addMessage(text, sender) {
        const div = document.createElement("div");
        div.className = `msg ${sender}`;
        div.innerText = text;

        chat.appendChild(div);
        chat.scrollTop = chat.scrollHeight;
    }

    function addSegments(segments, videoId) {
        segments.forEach(seg => {
            const div = document.createElement("div");
            div.className = "msg bot";

            const sentence = document.createElement("p");
            sentence.textContent = seg.sentence;

            const timestamp = document.createElement("small");
            timestamp.textContent = `⏱ ${seg.timestamp}`;

            const parts = String(seg.timestamp || "0:0").split(":").map(Number);
            const seconds = parts.reduce((total, part) => total * 60 + part, 0);
            const videoUrl = new URL("https://www.youtube.com/watch");
            videoUrl.searchParams.set("v", videoId);
            videoUrl.searchParams.set("t", `${seconds}s`);

            const jump = document.createElement("button");
            jump.className = "jump";
            jump.textContent = "Jump";
            jump.dataset.url = videoUrl.toString();

            div.append(sentence, timestamp, document.createElement("br"), jump);
            chat.appendChild(div);
        });

        chat.scrollTop = chat.scrollHeight;

        document.querySelectorAll(".jump").forEach(btn => {
            btn.onclick = () => chrome.tabs.update({ url: btn.dataset.url });
        });
    }

    async function getCurrentVideoId() {
        const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
        const url = tabs[0].url;

        if (!url.includes("youtube.com/watch")) return null;

        return new URL(url).searchParams.get("v");
    }

    async function saveMessage(videoId, message) {
        const key = `chat_${videoId}`;
        const data = await chrome.storage.local.get(key);
        const history = data[key] || [];

        history.push(message);

        await chrome.storage.local.set({ [key]: history });
    }

    async function loadChat(videoId) {
        const key = `chat_${videoId}`;
        const data = await chrome.storage.local.get(key);
        const history = data[key] || [];

        chat.innerHTML = "";

        history.forEach(msg => {
            if (msg.type === "user") {
                addMessage(msg.text, "user");
            } else if (msg.type === "bot") {
                addSegments(msg.segments, videoId);
            }
        });
    }

    const videoId = await getCurrentVideoId();

    if (videoId) {
        await loadChat(videoId);
        try {
            const response = await fetch(
                `${apiBaseUrl}/process?video_id=${encodeURIComponent(videoId)}`,
                {
                method: "GET"
                }
            );
            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || `HTTP ${response.status}`);
            }
            addMessage("Video is ready. Ask a question.", "bot");
        } catch (err) {
            console.error("Process API failed", err);
            addMessage(`Could not prepare this video: ${err.message}`, "bot");
        }
    } else {
        addMessage("Open a YouTube video, then open this extension.", "bot");
    }

    btn.addEventListener("click", async () => {
        const query = input.value.trim();
        if (!query) return;

        const videoId = await getCurrentVideoId();

        if (!videoId) {
            addMessage("Not a YouTube video", "bot");
            return;
        }

        addMessage(query, "user");

        await saveMessage(videoId, {
            type: "user",
            text: query
        });

        input.value = "";

        addMessage("Thinking...", "bot");

        try {
            const response = await fetch(
                `${apiBaseUrl}/ask?query=${encodeURIComponent(query)}&video_id=${encodeURIComponent(videoId)}`
            );
            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || `HTTP ${response.status}`);
            }

            let data = await response.json();

            if (typeof data === "string") {
                data = JSON.parse(data);
            }
            if (!data || !Array.isArray(data.segments)) {
                throw new Error("The API returned an unexpected answer format.");
            }

            chat.removeChild(chat.lastChild);

            if (data.segments && data.segments.length > 0) {
                addSegments(data.segments, videoId);

                await saveMessage(videoId, {
                    type: "bot",
                    segments: data.segments
                });

            } else {
                addMessage("No results found", "bot");
            }

        } catch (err) {
            if (chat.lastChild && chat.lastChild.innerText === "Thinking...") {
                chat.removeChild(chat.lastChild);
            }
            addMessage(`Could not get an answer: ${err.message}`, "bot");
            console.error(err);
        }
    });

});