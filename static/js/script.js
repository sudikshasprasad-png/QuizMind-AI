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
        const flagBtn = document.getElementById("flagQuestionBtn");
        const submitBtn = document.getElementById("submitQuizBtn");
        const progressFill = document.getElementById("quizProgressFill");
        const answeredCounter = document.getElementById("answeredCounter");
        const timerEl = document.getElementById("quizTimerText");
        const timerPill = document.getElementById("quizTimerPill");
        const timeTakenInput = document.getElementById("timeTakenInput");

        const quizId = quizForm.dataset.quizId || "0";
        const storageKey = `quizmind_answers_${quizId}`;
        const flagStorageKey = `quizmind_flags_${quizId}`;
        const totalSeconds = parseInt(quizForm.dataset.totalSeconds || "300", 10);
        let remainingSeconds = totalSeconds;
        let currentIndex = 0;
        let isAutoSubmitting = false;

        // Restore saved selections & flags in current browser session
        let savedSelections = {};
        let flaggedIndices = new Set();
        try {
            savedSelections = JSON.parse(sessionStorage.getItem(storageKey) || "{}");
            const rawFlags = JSON.parse(sessionStorage.getItem(flagStorageKey) || "[]");
            if (Array.isArray(rawFlags)) flaggedIndices = new Set(rawFlags);
        } catch (err) {
            savedSelections = {};
            flaggedIndices = new Set();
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

        const refreshFlagUI = () => {
            pills.forEach((pill, i) => {
                pill.classList.toggle("flagged", flaggedIndices.has(i));
            });
            if (flagBtn) {
                const isFlagged = flaggedIndices.has(currentIndex);
                flagBtn.classList.toggle("btn-flagged-active", isFlagged);
                flagBtn.textContent = isFlagged ? "\u2691 Flagged" : "\u2691 Flag for review";
            }
        };

        const toggleFlagCurrent = () => {
            if (flaggedIndices.has(currentIndex)) {
                flaggedIndices.delete(currentIndex);
            } else {
                flaggedIndices.add(currentIndex);
            }
            try {
                sessionStorage.setItem(flagStorageKey, JSON.stringify(Array.from(flaggedIndices)));
            } catch (err) {
                // ignore storage errors
            }
            refreshFlagUI();
        };

        const showSlide = (idx) => {
            if (idx < 0 || idx >= slides.length) return;
            currentIndex = idx;
            slides.forEach((slide, i) => slide.classList.toggle("active", i === idx));
            pills.forEach((pill, i) => pill.classList.toggle("current", i === idx));

            if (prevBtn) prevBtn.disabled = idx === 0;
            if (nextBtn) nextBtn.style.display = idx === slides.length - 1 ? "none" : "inline-flex";
            refreshFlagUI();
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
        if (flagBtn) {
            flagBtn.addEventListener("click", toggleFlagCurrent);
        }
        pills.forEach((pill, idx) => {
            pill.addEventListener("click", () => showSlide(idx));
        });

        // Keyboard shortcuts during quiz attempt
        document.addEventListener("keydown", (e) => {
            const tag = e.target && e.target.tagName;
            if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
                if (e.target.type !== "radio") return;
            }
            if (e.key === "ArrowLeft") {
                showSlide(currentIndex - 1);
            } else if (e.key === "ArrowRight") {
                showSlide(currentIndex + 1);
            } else if (e.key === "f" || e.key === "F") {
                e.preventDefault();
                toggleFlagCurrent();
            } else if (["1", "2", "3", "4"].includes(e.key)) {
                const activeSlide = slides[currentIndex];
                if (!activeSlide) return;
                const radios = activeSlide.querySelectorAll("input[type='radio']");
                const targetRadio = radios[parseInt(e.key, 10) - 1];
                if (targetRadio) {
                    targetRadio.checked = true;
                    targetRadio.dispatchEvent(new Event("change", { bubbles: true }));
                }
            }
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
            sessionStorage.removeItem(flagStorageKey);
            if (submitBtn) {
                submitBtn.disabled = true;
                submitBtn.textContent = "Evaluating Answers...";
            }
        });
    }

    // 7. Result page question review filter (All / Incorrect / Correct)
    const reviewFilterBtns = document.querySelectorAll("[data-review-filter]");
    const reviewCards = document.querySelectorAll(".review-card[data-review-status]");
    if (reviewFilterBtns.length && reviewCards.length) {
        reviewFilterBtns.forEach((btn) => {
            btn.addEventListener("click", () => {
                const mode = btn.dataset.reviewFilter;
                reviewFilterBtns.forEach((b) => {
                    b.classList.toggle("btn-primary", b === btn);
                    b.classList.toggle("btn-outline", b !== btn);
                });
                reviewCards.forEach((card) => {
                    const status = card.dataset.reviewStatus;
                    const visible = mode === "all" || status === mode;
                    card.classList.toggle("is-hidden", !visible);
                });
            });
        });
    }

    // 8. History table live search & filtering
    const historySearch = document.getElementById("historySearchInput");
    const historySource = document.getElementById("historySourceFilter");
    const historyDiff = document.getElementById("historyDiffFilter");
    const historyTable = document.getElementById("historyAttemptsTable");
    if (historyTable && (historySearch || historySource || historyDiff)) {
        const rows = Array.from(historyTable.querySelectorAll("tbody tr"));
        const applyHistoryFilters = () => {
            const q = (historySearch ? historySearch.value : "").trim().toLowerCase();
            const src = historySource ? historySource.value : "all";
            const diff = historyDiff ? historyDiff.value : "all";
            rows.forEach((row) => {
                const topic = row.dataset.topic || "";
                const rSrc = row.dataset.source || "";
                const rDiff = row.dataset.difficulty || "";
                const ok = (!q || topic.includes(q))
                    && (src === "all" || rSrc === src)
                    && (diff === "all" || rDiff === diff);
                row.style.display = ok ? "" : "none";
            });
        };
        if (historySearch) historySearch.addEventListener("input", applyHistoryFilters);
        if (historySource) historySource.addEventListener("change", applyHistoryFilters);
        if (historyDiff) historyDiff.addEventListener("change", applyHistoryFilters);
    }

    // 9. Flashcards study mode
    const fcStage = document.getElementById("flashcardStage");
    if (fcStage) {
        let cards = [];
        try {
            cards = JSON.parse(fcStage.dataset.cards || "[]");
        } catch (err) {
            cards = [];
        }
        let cardIdx = 0;
        let isFlipped = false;

        const deckSelector = document.getElementById("deckSelector");
        const shuffleBtn = document.getElementById("shuffleDeckBtn");
        const fcBox = document.getElementById("flashcardBox");
        const fcFront = document.getElementById("flashcardFront");
        const fcBack = document.getElementById("flashcardBack");
        const fcCounter = document.getElementById("flashcardCounter");
        const fcQuestion = document.getElementById("fcQuestionText");
        const fcFigure = document.getElementById("fcFigureContainer");
        const fcAnswer = document.getElementById("fcAnswerText");
        const fcExplanation = document.getElementById("fcExplanationText");
        const fcPrev = document.getElementById("fcPrevBtn");
        const fcNext = document.getElementById("fcNextBtn");
        const fcFlip = document.getElementById("fcFlipBtn");

        const renderCard = () => {
            if (!cards.length) return;
            const c = cards[cardIdx];
            isFlipped = false;
            if (fcFront) fcFront.classList.remove("is-hidden");
            if (fcBack) fcBack.classList.add("is-hidden");
            if (fcCounter) fcCounter.textContent = `Card ${cardIdx + 1} of ${cards.length}`;
            if (fcQuestion) fcQuestion.textContent = c.question_text || "";
            if (fcAnswer) fcAnswer.textContent = `${c.answer_key}: ${c.answer_text}`;
            if (fcExplanation) fcExplanation.innerHTML = `<strong>Explanation:</strong> ${c.explanation || ""}`;

            if (fcFigure) {
                fcFigure.innerHTML = "";
                if (c.figure_path) {
                    const fig = document.createElement("figure");
                    fig.className = "question-figure-box";
                    const img = document.createElement("img");
                    img.src = `/static/${c.figure_path}`;
                    img.alt = c.figure_caption || "Flashcard Figure";
                    img.className = "question-figure-img";
                    fig.appendChild(img);
                    fcFigure.appendChild(fig);
                } else if (c.figure_svg) {
                    const fig = document.createElement("figure");
                    fig.className = "question-figure-box";
                    const wrap = document.createElement("div");
                    wrap.className = "question-figure-svg";
                    wrap.innerHTML = c.figure_svg;
                    fig.appendChild(wrap);
                    fcFigure.appendChild(fig);
                }
            }
            if (fcPrev) fcPrev.disabled = cardIdx === 0;
            if (fcNext) fcNext.disabled = cardIdx === cards.length - 1;
        };

        const flipCard = () => {
            isFlipped = !isFlipped;
            if (fcFront) fcFront.classList.toggle("is-hidden", isFlipped);
            if (fcBack) fcBack.classList.toggle("is-hidden", !isFlipped);
        };

        if (deckSelector) {
            deckSelector.addEventListener("change", () => {
                if (deckSelector.value) window.location.href = deckSelector.value;
            });
        }
        if (shuffleBtn) {
            shuffleBtn.addEventListener("click", () => {
                for (let i = cards.length - 1; i > 0; i -= 1) {
                    const j = Math.floor(Math.random() * (i + 1));
                    [cards[i], cards[j]] = [cards[j], cards[i]];
                }
                cardIdx = 0;
                renderCard();
            });
        }
        if (fcBox) fcBox.addEventListener("click", flipCard);
        if (fcFlip) fcFlip.addEventListener("click", flipCard);
        if (fcPrev) fcPrev.addEventListener("click", () => { if (cardIdx > 0) { cardIdx -= 1; renderCard(); } });
        if (fcNext) fcNext.addEventListener("click", () => { if (cardIdx < cards.length - 1) { cardIdx += 1; renderCard(); } });

        document.addEventListener("keydown", (e) => {
            if (e.target && e.target.tagName === "SELECT") return;
            if (e.key === "ArrowLeft" && cardIdx > 0) { cardIdx -= 1; renderCard(); }
            else if (e.key === "ArrowRight" && cardIdx < cards.length - 1) { cardIdx += 1; renderCard(); }
            else if (e.key === " ") { e.preventDefault(); flipCard(); }
        });

        renderCard();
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
