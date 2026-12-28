"use strict";
/* CodeBuddy front-end helpers.
   The browser never decides if an answer is right: it sends the answer to Flask
   and shows the result Flask sends back. */

// ---------- small helpers ----------
function csrfToken() {
  return document.querySelector('meta[name="csrf-token"]').content;
}

async function postJSON(url, body) {
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken() },
      body: JSON.stringify(body),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) return { error: data.error || "Something went wrong. Please try again." };
    return data;
  } catch (err) {
    return { error: "Could not reach the server. Check your connection and try again." };
  }
}

// el("div", {class: "x", text: "hi"}, child1, child2) builds a DOM element safely.
function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === false || value === null || value === undefined) continue;
    if (key === "text") node.textContent = value;
    else if (key === "class") node.className = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  children.forEach((child) => node.append(child));
  return node;
}

function toast(message) {
  const area = document.getElementById("toast-area");
  const item = el("div", { class: "toast", text: message });
  area.append(item);
  setTimeout(() => item.remove(), 4500);
}

function announceRewards(result) {
  if (result.xp_gained > 0) toast("+" + result.xp_gained + " XP earned! ⭐");
  (result.new_badges || []).forEach((name) => toast("🏅 New badge: " + name + "!"));
}

// ---------- navigation + print ----------
(function setupChrome() {
  const toggle = document.getElementById("nav-toggle");
  const links = document.getElementById("nav-links");
  if (toggle && links) {
    const closeMenu = () => {
      links.classList.remove("open");
      toggle.setAttribute("aria-expanded", "false");
    };

    toggle.addEventListener("click", () => {
      const open = links.classList.toggle("open");
      toggle.setAttribute("aria-expanded", String(open));
    });

    links.addEventListener("click", (event) => {
      if (event.target.closest("a")) closeMenu();
    });

    document.addEventListener("click", (event) => {
      if (!toggle.contains(event.target) && !links.contains(event.target)) {
        closeMenu();
      }
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") closeMenu();
    });
  }
  const printButton = document.getElementById("print-btn");
  if (printButton) printButton.addEventListener("click", () => window.print());
})();

// ---------- one question card (choice or arrange) ----------
/* opts: url (where to check), title, solved, oneShot (quiz mode), extra, onResult(res, answer) */
function renderQuestion(host, q, opts) {
  const card = el("article", { class: "q-card" });
  if (opts.title) card.append(el("h3", { class: "q-title", text: opts.title }));
  card.append(el("p", { class: "q-prompt", text: q.prompt }));
  if (q.code) card.append(el("pre", { class: "code-block" }, el("code", { text: q.code })));

  let getAnswer;
  let lockInputs;

  if (q.type === "choice") {
    const fieldset = el("fieldset", { class: "options" }, el("legend", { class: "sr-only", text: "Choose one answer" }));
    q.options.forEach((option, i) => {
      const id = q.id + "-option-" + i;
      const input = el("input", { type: "radio", name: "answer-" + q.id, id: id, value: option });
      fieldset.append(el("label", { class: "opt", for: id }, input, el("span", { text: option })));
    });
    card.append(fieldset);
    getAnswer = () => {
      const picked = fieldset.querySelector("input:checked");
      return picked ? picked.value : null;
    };
    lockInputs = (on) => fieldset.querySelectorAll("input").forEach((input) => (input.disabled = on));
  } else {
    // arrange: tap the steps in the right order
    const looksLikeCode = q.options.some((text) => /[():=]/.test(text));
    const pool = el("div", { class: "arr-pool", "aria-label": "Steps to choose from" });
    const chosen = el("ol", { class: "arr-answer", "aria-label": "Your order" });
    const clearButton = el("button", { class: "btn btn-ghost btn-small", type: "button", text: "Start again" });
    let order = []; // indexes into q.options, in the order the child tapped them
    let locked = false;

    const draw = () => {
      pool.replaceChildren();
      chosen.replaceChildren();
      q.options.forEach((text, i) => {
        if (order.includes(i)) return;
        const chip = el("button", { type: "button", class: "chip" + (looksLikeCode ? " chip-code" : ""), text: text });
        chip.disabled = locked;
        chip.addEventListener("click", () => { order.push(i); draw(); });
        pool.append(chip);
      });
      if (order.length === 0) chosen.append(el("li", { class: "arr-empty", text: "Tap the steps below to build your answer." }));
      order.forEach((optionIndex, position) => {
        const chip = el("button", { type: "button", class: "chip chip-chosen" + (looksLikeCode ? " chip-code" : ""),
          text: q.options[optionIndex], "aria-label": "Step " + (position + 1) + ": " + q.options[optionIndex] + ". Tap to remove." });
        chip.disabled = locked;
        chip.addEventListener("click", () => { order.splice(position, 1); draw(); });
        chosen.append(el("li", null, chip));
      });
      clearButton.disabled = locked;
    };
    clearButton.addEventListener("click", () => { order = []; draw(); });
    card.append(el("p", { class: "output-label", text: "Your order:" }), chosen,
      el("p", { class: "output-label", text: "Steps:" }), pool, clearButton);
    draw();
    getAnswer = () => (order.length === q.options.length ? order.map((i) => q.options[i]) : null);
    lockInputs = (on) => { locked = on; draw(); };
  }

  const feedback = el("div", { class: "feedback", role: "status", "aria-live": "polite" });
  const checkButton = el("button", { class: "btn btn-yellow", type: "button", text: "Check Answer" });
  const hintButton = el("button", { class: "btn btn-ghost", type: "button", "aria-expanded": "false", text: "💡 Hint" });
  const hintBox = el("p", { class: "hint", hidden: true, text: "💡 " + q.hint });
  card.append(el("div", { class: "q-actions" }, checkButton, hintButton), hintBox, feedback);

  function say(kind, message) {
    feedback.className = "feedback feedback-" + kind;
    feedback.textContent = message;
  }
  function finish(kind, message) {
    card.classList.add(kind === "good" ? "solved" : "answered");
    lockInputs(true);
    checkButton.hidden = true;
    say(kind, message);
  }

  hintButton.addEventListener("click", () => {
    hintBox.hidden = !hintBox.hidden;
    hintButton.setAttribute("aria-expanded", String(!hintBox.hidden));
  });

  checkButton.addEventListener("click", async () => {
    const answer = getAnswer();
    if (answer === null) {
      say("warn", q.type === "choice" ? "Pick an answer first." : "Tap every step to put them in order first.");
      return;
    }
    checkButton.disabled = true;
    const result = await postJSON(opts.url, Object.assign({ question_id: q.id, answer: answer }, opts.extra || {}));
    checkButton.disabled = false;
    if (result.error) { say("bad", "⚠️ " + result.error); return; }
    if (result.correct) finish("good", "✅ Correct! " + result.message);
    else if (opts.oneShot) finish("bad", "❌ " + result.message);
    else say("bad", "❌ " + result.message);
    if (opts.onResult) opts.onResult(result, answer);
  });

  if (opts.solved) finish("good", "✅ You already solved this one. Well done!");
  host.append(card);
  return card;
}

// ---------- robot game ----------
const ROBOT_DIRS = { N: [0, -1], E: [1, 0], S: [0, 1], W: [-1, 0] };
const ROBOT_ORDER = ["N", "E", "S", "W"];
const ROBOT_ROTATION = { N: 0, E: 90, S: 180, W: 270 };
const ROBOT_NAMES = { N: "north", E: "east", S: "south", W: "west" };
const COMMAND_ICONS = { forward: "⬆️", backward: "⬇️", left: "↶", right: "↷" };

/* Builds a robot game inside `host`. opts.onSolved(result) is called when the server confirms. */
function createRobot(host, mission, opts) {
  host.replaceChildren();
  const rocks = new Set(mission.rocks.map((rock) => rock.join(",")));
  let x, y, facing, commands, locked;

  const grid = el("div", { class: "robot-grid", role: "img" });
  grid.style.gridTemplateColumns = "repeat(" + mission.width + ", 1fr)";
  const cells = [];
  for (let row = 0; row < mission.height; row++) {
    for (let col = 0; col < mission.width; col++) {
      const cell = el("div", { class: "cell" });
      if (rocks.has(col + "," + row)) cell.append(el("span", { class: "cell-icon", "aria-hidden": "true", text: "🪨" }));
      if (col === mission.target[0] && row === mission.target[1]) {
        cell.classList.add("target");
        cell.append(el("span", { class: "cell-icon", "aria-hidden": "true", text: "⭐" }));
      }
      cells.push(cell);
      grid.append(cell);
    }
  }
  const arrow = el("span", { class: "robot-arrow", "aria-hidden": "true", text: "▲" });
  const piece = el("div", { class: "robot-piece" }, el("span", { "aria-hidden": "true", text: "🤖" }), arrow);

  const message = el("p", { class: "robot-message", role: "status", "aria-live": "polite" });
  const stepCounter = el("strong", { id: "step-count", text: "0" });
  const history = el("p", { class: "robot-history", "aria-label": "Commands so far" });
  const buttons = {};
  const pad = el("div", { class: "robot-pad" });
  [["forward", "⬆️ Forward"], ["left", "↶ Turn left"], ["right", "↷ Turn right"], ["backward", "⬇️ Backward"]].forEach(([cmd, label]) => {
    buttons[cmd] = el("button", { class: "btn btn-purple", type: "button", text: label });
    buttons[cmd].addEventListener("click", () => act(cmd));
    pad.append(buttons[cmd]);
  });
  const resetButton = el("button", { class: "btn btn-light", type: "button", text: "🔄 Reset" });
  resetButton.addEventListener("click", reset);

  const instructions = el("ul", { class: "robot-help" },
    el("li", { text: "Forward moves one square the way the robot is facing." }),
    el("li", { text: "Turn left or right to change direction. The ▲ arrow shows where the robot faces." }),
    el("li", { text: "Rocks 🪨 and the edge of the grid block the robot. Reach the star ⭐ to win!" }));

  host.append(
    el("p", { class: "mission-tip", text: mission.tip }),
    el("div", { class: "robot-layout" },
      el("div", null, grid),
      el("div", { class: "robot-side" },
        el("p", { class: "step-line" }, "Steps: ", stepCounter),
        pad, resetButton, message, history)),
    instructions);

  function draw() {
    cells[y * mission.width + x].append(piece);
    arrow.style.transform = "rotate(" + ROBOT_ROTATION[facing] + "deg)";
    stepCounter.textContent = String(commands.length);
    history.textContent = commands.length ? "Moves: " + commands.map((c) => COMMAND_ICONS[c]).join(" ") : "";
    grid.setAttribute("aria-label", "Grid " + mission.width + " by " + mission.height + ". Robot at column " + (x + 1) +
      ", row " + (y + 1) + ", facing " + ROBOT_NAMES[facing] + ". Star at column " + (mission.target[0] + 1) +
      ", row " + (mission.target[1] + 1) + ".");
  }
  function say(kind, text) { message.className = "robot-message " + kind; message.textContent = text; }
  function setButtons(disabled) {
    Object.values(buttons).forEach((button) => (button.disabled = disabled));
  }
  function bump(text) {
    say("bad", text);
    piece.classList.remove("shake");
    void piece.offsetWidth; // restart the animation
    piece.classList.add("shake");
  }

  function reset() {
    [x, y] = mission.start;
    facing = mission.facing;
    commands = [];
    locked = false;
    setButtons(false);
    say("", "Use the buttons to guide the robot to the star.");
    draw();
  }

  function act(command) {
    if (locked) return;
    if (command === "left" || command === "right") {
      facing = ROBOT_ORDER[(ROBOT_ORDER.indexOf(facing) + (command === "right" ? 1 : 3)) % 4];
    } else {
      let [dx, dy] = ROBOT_DIRS[facing];
      if (command === "backward") { dx = -dx; dy = -dy; }
      const nx = x + dx, ny = y + dy;
      if (nx < 0 || ny < 0 || nx >= mission.width || ny >= mission.height) {
        bump("🚧 Bump! That is the edge of the grid, so the robot stays put.");
        return;
      }
      if (rocks.has(nx + "," + ny)) {
        bump("🪨 Bump! A rock is in the way, so the robot stays put.");
        return;
      }
      x = nx; y = ny;
    }
    commands.push(command);
    say("", "");
    draw();
    if (x === mission.target[0] && y === mission.target[1]) arrived();
  }

  async function arrived() {
    locked = true;
    setButtons(true);
    say("good", "⭐ You reached the star in " + commands.length + " steps! Checking...");
    const result = await postJSON("/api/robot/check", { mission_id: mission.id, commands: commands });
    if (result.error || !result.correct) {
      say("bad", result.error || result.message);
      return;
    }
    say("good", "🎉 " + result.message + " You used " + commands.length + " steps. Press Reset to play again.");
    announceRewards(result);
    if (opts.onSolved) opts.onSolved(result);
  }

  reset();
}

function initRobotPage(missions, solvedIds) {
  const tabs = document.getElementById("mission-tabs");
  const host = document.getElementById("robot-host");
  const solved = new Set(solvedIds);
  const tabButtons = {};

  function label(mission) { return (solved.has(String(mission.id)) ? "✅ " : "") + mission.title; }
  function select(mission) {
    Object.entries(tabButtons).forEach(([id, button]) => button.setAttribute("aria-pressed", String(Number(id) === mission.id)));
    createRobot(host, mission, {
      onSolved: () => { solved.add(String(mission.id)); tabButtons[mission.id].textContent = label(mission); },
    });
  }
  missions.forEach((mission) => {
    const button = el("button", { type: "button", class: "tab", "aria-pressed": "false", text: label(mission) });
    button.addEventListener("click", () => select(mission));
    tabButtons[mission.id] = button;
    tabs.append(button);
  });
  select(missions[0]);
}

// ---------- quiz ----------
function initQuiz(questions) {
  const root = document.getElementById("quiz-root");
  let index = 0;
  let answers = {};

  function showQuestion() {
    root.replaceChildren();
    const percent = Math.round((100 * index) / questions.length);
    const bar = el("div", { class: "progress", role: "progressbar", "aria-label": "Quiz progress", "aria-valuemin": "0",
      "aria-valuemax": String(questions.length), "aria-valuenow": String(index) }, el("span"));
    bar.firstChild.style.width = percent + "%";
    root.append(el("p", { class: "quiz-count", text: "Question " + (index + 1) + " of " + questions.length }), bar);

    const holder = el("div");
    root.append(holder);
    const q = questions[index];
    renderQuestion(holder, q, {
      url: "/api/quiz/check", oneShot: true,
      onResult: (result, answer) => {
        answers[q.id] = answer;
        const last = index === questions.length - 1;
        const next = el("button", { class: "btn btn-purple", type: "button", text: last ? "See my score 🎉" : "Next question →" });
        next.addEventListener("click", () => { if (last) showScore(); else { index++; showQuestion(); } });
        holder.append(next);
        next.focus();
      },
    });
  }

  async function showScore() {
    root.replaceChildren(el("p", { text: "Counting your points..." }));
    const result = await postJSON("/api/quiz/submit", { answers: answers });
    root.replaceChildren();
    if (result.error) {
      root.append(el("p", { class: "feedback feedback-bad", text: "⚠️ " + result.error }));
      return;
    }
    announceRewards(result);
    const stars = result.score === result.total ? "🌟🌟🌟" : result.score >= result.total / 2 ? "🌟🌟" : "🌟";
    const xpText = result.xp_gained > 0 ? "You earned " + result.xp_gained + " XP!" :
      "XP is only paid the first time you finish the quiz, but practice makes perfect!";
    const retry = el("button", { class: "btn btn-yellow", type: "button", text: "🔁 Try again" });
    retry.addEventListener("click", () => { index = 0; answers = {}; showQuestion(); });
    root.append(el("div", { class: "score-box" },
      el("p", { class: "score-stars", "aria-hidden": "true", text: stars }),
      el("h2", { text: "You scored " + result.score + " out of " + result.total }),
      el("p", { text: xpText }),
      el("p", { class: "muted", text: "Best score: " + result.best + " / " + result.total }),
      retry));
    retry.focus();
  }
  showQuestion();
}

// ---------- code lab ----------
function initCodeLab(challenges, solvedIds) {
  challenges.forEach((challenge) => {
    renderQuestion(document.getElementById("lab-q-" + challenge.id), challenge.question, {
      url: "/api/lab/check",
      solved: solvedIds.includes(challenge.id),
      onResult: (result) => {
        if (!result.correct) return;
        document.getElementById("lab-done-" + challenge.id).hidden = false;
        announceRewards(result);
      },
    });
  });
}

// ---------- level page ----------
function initLevelPage(level) {
  const host = document.getElementById("challenge-host");
  const taskCount = document.getElementById("task-count");
  const progressBar = document.getElementById("level-progress");
  let done = level.tasksDone;

  function showProgress() {
    taskCount.textContent = done + " of " + level.tasksTotal + " challenges done";
    progressBar.firstElementChild.style.width = Math.round((100 * done) / level.tasksTotal) + "%";
    progressBar.setAttribute("aria-valuenow", String(done));
  }

  function levelFinished(result) {
    const status = document.getElementById("level-status");
    status.className = "pill pill-done";
    status.textContent = "✅ COMPLETED";
    const banner = document.getElementById("complete-banner");
    document.getElementById("complete-text").textContent =
      "You earned " + level.xp + " XP and unlocked " + (level.id < 8 ? "the next level!" : "your Coding Champion certificate!");
    banner.hidden = false;
    const next = document.getElementById("next-level-btn");
    next.href = level.id < 8 ? "/level/" + (level.id + 1) : "/certificate";
    next.classList.remove("btn-locked");
    next.removeAttribute("aria-disabled");
    next.textContent = level.id < 8 ? "Next Level →" : "🎓 Certificate";
    banner.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  level.questions.forEach((q, i) => {
    renderQuestion(host, q, {
      title: "Challenge " + (i + 1),
      url: "/api/level/" + level.id + "/check",
      solved: level.solved.includes(q.id),
      onResult: (result) => {
        if (!result.correct) return;
        done = result.tasks_done;
        showProgress();
        announceRewards(result);
        if (result.level_completed) levelFinished(result);
      },
    });
  });

  if (level.robot) {
    let robotSolved = level.robot.solved;
    const card = el("article", { class: "q-card" + (robotSolved ? " solved" : "") },
      el("h3", { class: "q-title", text: "Challenge " + (level.questions.length + 1) + ": Robot mission" }),
      el("p", { class: "q-prompt", text: "Guide the robot to the star to finish this level." }));
    const robotHost = el("div");
    card.append(robotHost);
    host.append(card);
    createRobot(robotHost, level.robot.mission, {
      onSolved: (result) => {
        if (!robotSolved) { robotSolved = true; done += 1; }
        card.classList.add("solved");
        showProgress();
        if (result.level_completed) levelFinished(result);
      },
    });
  }
}

// ---------- CodeBuddy virtual pet ----------
(function initVirtualPet() {
  const pet = document.getElementById("virtual-pet");
  if (!pet) return;

  const avatar = document.getElementById("pet-avatar");
  const speech = document.getElementById("pet-speech");
  const mood = document.getElementById("pet-mood");

  const reactions = {
    pet: {
      mood: "happy",
      label: "🥰 Happy",
      message: "Purr... I love your attention! 💙",
      animation: "pet-bounce"
    },
    feed: {
      mood: "excited",
      label: "😋 Excited",
      message: "Yummy! Thank you for the treat! 🍎",
      animation: "pet-wiggle"
    },
    play: {
      mood: "playful",
      label: "🤩 Playful",
      message: "Yay! Let's play together! 🎾",
      animation: "pet-jump"
    },
    rest: {
      mood: "sleepy",
      label: "😴 Sleepy",
      message: "Zzz... Time for a little rest. 🌙",
      animation: "pet-rest"
    }
  };

  let animationTimer;

  pet.querySelectorAll("[data-pet-action]").forEach((button) => {
    button.addEventListener("click", () => {
      const action = button.dataset.petAction;
      const reaction = reactions[action];
      if (!reaction) return;

      clearTimeout(animationTimer);

      avatar.dataset.mood = reaction.mood;
      mood.textContent = reaction.label;
      speech.textContent = reaction.message;

      const threeD = window.CodeBuddyPet3D;

      if (threeD) {
        if (action === "pet") {
          threeD.setMode("Sit");
          threeD.pet();
        }

        if (action === "feed") {
          threeD.feed();
        }

        if (action === "play") {
          threeD.setMode("Walk");
          animationTimer = setTimeout(() => {
            threeD.jump();
            setTimeout(() => threeD.setMode("Sit"), 900);
          }, 1000);
        }

        if (action === "rest") {
          threeD.setMode("Sleep");
        }
      }
    });
  });
})();
