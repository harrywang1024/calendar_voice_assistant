// static/main.js
let mediaRecorder;
let audioChunks = [];

const startBtn = document.getElementById("startBtn");
const stopBtn = document.getElementById("stopBtn");
const statusEl = document.getElementById("status");
const replyAudio = document.getElementById("replyAudio");
// 只要用户第一次点击页面任意位置 → 播放欢迎语
window.addEventListener("click", () => {
    activateAudio();
}, { once: true });

let welcomePlayed = false;

function activateAudio() {
    if (welcomePlayed) return;
    welcomePlayed = true;

    console.log("🔊 播放欢迎语音...");

    const audio = new Audio("/welcome_tts");
    audio.play().catch(err => console.warn("播放失败：", err));
}

async function initMedia() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaRecorder = new MediaRecorder(stream);

        mediaRecorder.ondataavailable = (e) => {
            audioChunks.push(e.data);
        };

        mediaRecorder.onstop = async () => {
            const blob = new Blob(audioChunks, { type: "audio/webm" });
            audioChunks = [];

            statusEl.textContent = "正在发送语音，请稍候...";

            const formData = new FormData();
            formData.append("audio", blob, "recording.webm");

            try {
                const resp = await fetch("/speech", {
                    method: "POST",
                    body: formData,
                });

                if (!resp.ok) {
                    statusEl.textContent = "后端处理出错了。";
                    return;
                }

                const arrayBuffer = await resp.arrayBuffer();
                const audioBlob = new Blob([arrayBuffer], { type: "audio/mpeg" });
                const url = URL.createObjectURL(audioBlob);

                replyAudio.src = url;
                replyAudio.style.display = "block";
                replyAudio.play();

                statusEl.textContent = "已收到助手回复。";
            } catch (err) {
                console.error(err);
                statusEl.textContent = "网络错误或服务器错误。";
            }
        };
    } catch (err) {
        console.error("无法获取麦克风权限:", err);
        statusEl.textContent = "无法获取麦克风权限，请检查浏览器设置。";
    }
}

startBtn.addEventListener("click", async () => {
    if (!mediaRecorder) {
        await initMedia();
    }
    audioChunks = [];
    mediaRecorder.start();
    startBtn.disabled = true;
    stopBtn.disabled = false;
    statusEl.textContent = "正在录音，请说出你的日程...";
});

stopBtn.addEventListener("click", () => {
    mediaRecorder.stop();
    startBtn.disabled = false;
    stopBtn.disabled = true;
    statusEl.textContent = "录音结束，正在处理...";
});
