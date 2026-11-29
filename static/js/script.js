document.addEventListener("DOMContentLoaded", () => {
    // 1. Mobile navigation & sidebar toggle
    const mobileMenuBtn = document.getElementById("mobileMenuBtn");
    const navLinks = document.getElementById("navLinks");
    const sidebar = document.getElementById("appSidebar");

    if (mobileMenuBtn && navLinks) {
        mobileMenuBtn.addEventListener("click", () => {
            navLinks.classList.toggle("open");
        });
    }

    if (mobileMenuBtn && sidebar) {
        mobileMenuBtn.addEventListener("click", () => {
            sidebar.classList.toggle("open");
        });
    }

    // 2. Dismiss flash alerts
    document.querySelectorAll(".alert-close").forEach((btn) => {
        btn.addEventListener("click", () => {
            const alertEl = btn.closest(".alert");
            if (alertEl) alertEl.remove();
        });
    });

    // 3. Generate Quiz mode tabs (Topic vs PDF)
    const modeTabs = document.querySelectorAll("[data-mode-tab]");
    const tabPanels = document.querySelectorAll("[data-mode-panel]");
    if (modeTabs.length && tabPanels.length) {
        modeTabs.forEach((tab) => {
            tab.addEventListener("click", () => {
                const target = tab.dataset.modeTab;
                modeTabs.forEach((t) => {
                    t.classList.toggle("active", t === tab);
                    t.setAttribute("aria-selected", String(t === tab));
                });
                tabPanels.forEach((p) => {
                    p.classList.toggle("active", p.dataset.modePanel === target);
                });
            });
        });
    }

    document.querySelectorAll("[data-topic-example]").forEach((example) => {
        example.addEventListener("click", () => {
            const topicInput = document.getElementById("topicInput");
            if (!topicInput) return;
            const topicTab = document.querySelector('[data-mode-tab="topic"]');
            if (topicTab) topicTab.click();
            topicInput.value = example.dataset.topicExample || "";
            topicInput.focus();
        });
    });

    // 4. PDF Dropzone interaction
    const dropzone = document.getElementById("pdfDropzone");
    const fileInput = document.getElementById("pdfFileInput");
    const dropzoneTitle = document.getElementById("dropzoneTitle");
    const uploadMark = document.getElementById("uploadMark");
    const fileLabel = document.getElementById("selectedFileName");

    if (dropzone && fileInput) {
        const updateFileDisplay = (file) => {
            if (!file) {
                if (dropzoneTitle) dropzoneTitle.classList.remove("is-hidden");
                if (uploadMark) uploadMark.textContent = "↑";
                if (fileLabel) fileLabel.textContent = "Text-based PDF files up to 10 MB";
                return;
            }
            const sizeMb = (file.size / (1024 * 1024)).toFixed(2);
            if (dropzoneTitle) dropzoneTitle.classList.add("is-hidden");
            if (uploadMark) uploadMark.textContent = "✓";
            if (fileLabel) {
                fileLabel.textContent = `${file.name} (${sizeMb} MB)`;
                fileLabel.style.fontWeight = "700";
                fileLabel.style.color = "var(--primary-dark)";
            }
        };

        dropzone.addEventListener("click", () => fileInput.click());
        fileInput.addEventListener("change", () => {
            updateFileDisplay(fileInput.files.length ? fileInput.files[0] : null);
        });

        dropzone.addEventListener("dragover", (e) => {
            e.preventDefault();
            dropzone.classList.add("dragover");
        });
        dropzone.addEventListener("dragleave", () => {
            dropzone.classList.remove("dragover");
        });
        dropzone.addEventListener("drop", (e) => {
            e.preventDefault();
            dropzone.classList.remove("dragover");
            if (e.dataTransfer.files.length) {
                fileInput.files = e.dataTransfer.files;
                updateFileDisplay(e.dataTransfer.files[0]);
            }
        });
    }

    // 5. Loading indicator on AI quiz generation forms
    document.querySelectorAll("form[data-loading-form]").forEach((form) => {
        form.addEventListener("submit", () => {
            const btn = form.querySelector("button[type='submit']");
            if (btn) {
                btn.disabled = true;
                btn.textContent = "Generating Quiz with AI...";
            }
        });
    });

    // 6. Quiz attempt navigation, selection state, and countdown timer
    const quizForm = document.getElementById("quizForm");
    if (quizForm) {
        const slides = Array.from(document.querySelectorAll(".question-slide"));
        const pills = Array.from(document.querySelectorAll(".q-pill"));
        const prevBtn = document.getElementById("prevQuestionBtn");
        const nextBtn = document.getElementById("nextQuestionBtn");
        const submitBtn = document.getElementById("submitQuizBtn");
        const progressFill = document.getElementById("quizProgressFill");
        const answeredCounter = document.getElementById("answeredCounter");
        const timerEl = document.getElementById("quizTimerText");
        const timerPill = document.getElementById("quizTimerPill");
        const timeTakenInput = document.getElementById("timeTakenInput");

        const quizId = quizForm.dataset.quizId || "0";
        const storageKey = `quizmind_answers_${quizId}`;
        const totalSeconds = parseInt(quizForm.dataset.totalSeconds || "300", 10);
        let remainingSeconds = totalSeconds;
        let currentIndex = 0;
        let isAutoSubmitting = false;

        // Restore saved selections in current browser session
        let savedSelections = {};
        try {
            savedSelections = JSON.parse(sessionStorage.getItem(storageKey) || "{}");
        } catch (err) {
            savedSelections = {};
        }

        const applySavedSelections = () => {
            Object.entries(savedSelections).forEach(([inputName, val]) => {
                const radio = quizForm.querySelector(`input[name="${inputName}"][value="${val}"]`);
                if (radio) radio.checked = true;
            });
        };

        const refreshSelectionUI = () => {
            let answeredCount = 0;
            slides.forEach((slide, idx) => {
                const radios = slide.querySelectorAll("input[type='radio']");
                let hasAnswer = false;
                radios.forEach((radio) => {
                    const label = radio.closest(".option-label");
                    if (label) label.classList.toggle("selected", radio.checked);
                    if (radio.checked) hasAnswer = true;
                });
                if (hasAnswer) answeredCount += 1;
                if (pills[idx]) {
                    pills[idx].classList.toggle("answered", hasAnswer);
                }
            });

            if (answeredCounter) {
                answeredCounter.textContent = `${answeredCount} / ${slides.length} Answered`;
            }
            if (progressFill && slides.length > 0) {
                progressFill.style.width = `${(answeredCount / slides.length) * 100}%`;
            }
        };

        const showSlide = (idx) => {
            if (idx < 0 || idx >= slides.length) return;
            currentIndex = idx;
            slides.forEach((slide, i) => slide.classList.toggle("active", i === idx));
            pills.forEach((pill, i) => pill.classList.toggle("current", i === idx));

            if (prevBtn) prevBtn.disabled = idx === 0;
            if (nextBtn) nextBtn.style.display = idx === slides.length - 1 ? "none" : "inline-flex";
        };

        applySavedSelections();
        refreshSelectionUI();
        showSlide(0);

        quizForm.addEventListener("change", (e) => {
            if (e.target && e.target.type === "radio") {
                savedSelections[e.target.name] = e.target.value;
                try {
                    sessionStorage.setItem(storageKey, JSON.stringify(savedSelections));
                } catch (err) {
                    // ignore storage errors
                }
                refreshSelectionUI();
            }
        });

        if (prevBtn) {
            prevBtn.addEventListener("click", () => showSlide(currentIndex - 1));
        }
        if (nextBtn) {
            nextBtn.addEventListener("click", () => showSlide(currentIndex + 1));
        }
        pills.forEach((pill, idx) => {
            pill.addEventListener("click", () => showSlide(idx));
        });

        const formatTime = (secs) => {
            const mins = Math.floor(secs / 60);
            const rem = secs % 60;
            return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
        };

        if (timerEl) {
            timerEl.textContent = formatTime(remainingSeconds);
            const timerInterval = setInterval(() => {
                remainingSeconds -= 1;
                if (timeTakenInput) {
                    timeTakenInput.value = String(Math.max(0, totalSeconds - remainingSeconds));
                }
                if (remainingSeconds <= 60 && timerPill) {
                    timerPill.classList.add("warning");
                }
                if (remainingSeconds <= 0) {
                    clearInterval(timerInterval);
                    timerEl.textContent = "00:00";
                    isAutoSubmitting = true;
                    sessionStorage.removeItem(storageKey);
                    quizForm.submit();
                    return;
                }
                timerEl.textContent = formatTime(remainingSeconds);
            }, 1000);
        }

        quizForm.addEventListener("submit", (e) => {
            if (timeTakenInput) {
                timeTakenInput.value = String(Math.max(1, totalSeconds - remainingSeconds));
            }
            if (!isAutoSubmitting) {
                const answered = Object.keys(savedSelections).length;
                if (answered < slides.length) {
                    const proceed = window.confirm(
                        `You have answered ${answered} of ${slides.length} questions. Submit quiz now?`
                    );
                    if (!proceed) {
                        e.preventDefault();
                        return;
                    }
                }
            }
            sessionStorage.removeItem(storageKey);
            if (submitBtn) {
                submitBtn.disabled = true;
                submitBtn.textContent = "Evaluating Answers...";
            }
        });
    }
});

// Helper to render Chart.js visualizations cleanly
window.QuizMindCharts = {
    renderLineTrend(canvasId, labels, data) {
        const canvas = document.getElementById(canvasId);
        if (!canvas || typeof Chart === "undefined") return;
        new Chart(canvas, {
            type: "line",
            data: {
                labels: labels.length ? labels : ["No Quizzes Yet"],
                datasets: [{
                    label: "Score (%)",
                    data: data.length ? data : [0],
                    borderColor: "#0ea5e9",
                    backgroundColor: "rgba(14, 165, 233, 0.16)",
                    borderWidth: 3,
                    pointBackgroundColor: "#0284c7",
                    pointRadius: 5,
                    tension: 0.32,
                    fill: true
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: { beginAtZero: true, max: 100, ticks: { callback: (v) => v + "%" } }
                },
                plugins: { legend: { display: false } }
            }
        });
    },

    renderDifficultyBar(canvasId, labels, data) {
        const canvas = document.getElementById(canvasId);
        if (!canvas || typeof Chart === "undefined") return;
        new Chart(canvas, {
            type: "bar",
            data: {
                labels,
                datasets: [{
                    label: "Average Score (%)",
                    data,
                    backgroundColor: ["#7dd3fc", "#0ea5e9", "#0369a1"],
                    borderRadius: 8,
                    barThickness: 36
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: { beginAtZero: true, max: 100, ticks: { callback: (v) => v + "%" } }
                },
                plugins: { legend: { display: false } }
            }
        });
    },

    renderResultDoughnut(canvasId, correctCount, incorrectCount) {
        const canvas = document.getElementById(canvasId);
        if (!canvas || typeof Chart === "undefined") return;
        new Chart(canvas, {
            type: "doughnut",
            data: {
                labels: ["Correct", "Incorrect"],
                datasets: [{
                    data: [correctCount, incorrectCount],
                    backgroundColor: ["#0ea5e9", "#ef4444"],
                    borderWidth: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "68%",
                plugins: {
                    legend: { position: "bottom" }
                }
            }
        });
    }
};
