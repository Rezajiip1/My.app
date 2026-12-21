const express = require('express');
const http = require('http');
const { Server } = require('socket.io');
const cors = require('cors');
const path = require('path');

const app = express();
app.use(cors());
app.use(express.json());
app.use(express.static(path.join(__dirname, 'public')));

const server = http.createServer(app);
const io = new Server(server, {
  cors: { origin: '*', methods: ['GET', 'POST'] }
});

// ========== In-memory state ==========
const users = new Map(); // socketId -> user data
const crashRoom = {
  players: new Map(), // userId -> {username, amount, cashed, multi}
  phase: 'waiting', // waiting | flying | crashed
  multi: 1.00,
  crashPoint: 0,
  roundId: 0,
  timer: null
};

const arenaRoom = {
  players: new Map(), // userId -> {username, amount, color, isMe}
  phase: 'waiting', // waiting | countdown | rolling | result
  timeLeft: 20,
  timer: null,
  total: 0,
  winnerId: null,
  roundId: 0
};

const COLORS = ['#e74c3c','#2ecc71','#3498db','#f1c40f','#9b59b6','#e67e22','#1abc9c','#e91e63','#00bcd4','#8bc34a','#ff5722','#607d8b'];

function getPublicCrashPlayers() {
  return Array.from(crashRoom.players.entries()).map(([id, p]) => ({
    id,
    username: p.username,
    amount: p.amount,
    cashed: p.cashed,
    multi: p.multi,
    color: p.color
  }));
}

function getPublicArenaPlayers() {
  return Array.from(arenaRoom.players.entries()).map(([id, p]) => ({
    id,
    username: p.username,
    amount: p.amount,
    color: p.color
  }));
}

// ========== Socket.io ==========
io.on('connection', (socket) => {
  console.log('Connected:', socket.id);

  // User joins with Telegram data
  socket.on('auth', (data) => {
    const { id, username, first_name } = data;
    const displayName = username ? `@${username}` : (first_name || 'User');
    users.set(socket.id, {
      id: String(id),
      username: displayName,
      first_name: first_name || '',
      balance: 1000,
      socketId: socket.id
    });
    socket.emit('auth_ok', { balance: 1000, username: displayName });
    console.log('Auth:', displayName);
  });

  // ========== CRASH ==========
  socket.on('crash_join', () => {
    const user = users.get(socket.id);
    if (!user) return;

    socket.join('crash');
    // send current state
    socket.emit('crash_state', {
      phase: crashRoom.phase,
      multi: crashRoom.multi,
      players: getPublicCrashPlayers(),
      roundId: crashRoom.roundId
    });
  });

  socket.on('crash_bet', (amount) => {
    const user = users.get(socket.id);
    if (!user) return;
    amount = parseInt(amount);
    if (!amount || amount < 1 || amount > user.balance) {
      socket.emit('error_msg', 'مبلغ نامعتبر یا موجودی کافی نیست');
      return;
    }
    if (crashRoom.phase !== 'waiting') {
      socket.emit('error_msg', 'الان نمی‌توانید شرط ببندید');
      return;
    }

    user.balance -= amount;
    crashRoom.players.set(user.id, {
      username: user.username,
      amount,
      cashed: false,
      multi: 0,
      color: COLORS[crashRoom.players.size % COLORS.length],
      socketId: socket.id
    });

    socket.emit('balance_update', user.balance);
    io.to('crash').emit('crash_players', getPublicCrashPlayers());

    // start round if enough players or after short delay
    if (crashRoom.phase === 'waiting' && !crashRoom.timer) {
      crashRoom.timer = setTimeout(() => startCrashRound(), 5000);
    }
  });

  socket.on('crash_cashout', () => {
    const user = users.get(socket.id);
    if (!user) return;
    const player = crashRoom.players.get(user.id);
    if (!player || player.cashed || crashRoom.phase !== 'flying') return;

    player.cashed = true;
    player.multi = crashRoom.multi;
    const win = Math.floor(player.amount * crashRoom.multi);
    user.balance += win;
    socket.emit('balance_update', user.balance);
    socket.emit('crash_win', { amount: win, multi: crashRoom.multi });
    io.to('crash').emit('crash_players', getPublicCrashPlayers());
  });

  // ========== ARENA ==========
  socket.on('arena_join_room', () => {
    const user = users.get(socket.id);
    if (!user) return;
    socket.join('arena');
    socket.emit('arena_state', {
      phase: arenaRoom.phase,
      timeLeft: arenaRoom.timeLeft,
      players: getPublicArenaPlayers(),
      total: arenaRoom.total,
      roundId: arenaRoom.roundId
    });
  });

  socket.on('arena_bet', (amount) => {
    const user = users.get(socket.id);
    if (!user) return;
    amount = parseInt(amount);
    if (!amount || amount < 1 || amount > user.balance) {
      socket.emit('error_msg', 'مبلغ نامعتبر یا موجودی کافی نیست');
      return;
    }
    if (arenaRoom.phase !== 'waiting' && arenaRoom.phase !== 'countdown') {
      socket.emit('error_msg', 'الان نمی‌توانید شرکت کنید');
      return;
    }

    const existing = arenaRoom.players.get(user.id);
    if (existing) {
      // add more
      existing.amount += amount;
      user.balance -= amount;
    } else {
      user.balance -= amount;
      arenaRoom.players.set(user.id, {
        username: user.username,
        amount,
        color: COLORS[arenaRoom.players.size % COLORS.length],
        socketId: socket.id
      });
    }

    arenaRoom.total = Array.from(arenaRoom.players.values()).reduce((s, p) => s + p.amount, 0);
    socket.emit('balance_update', user.balance);
    io.to('arena').emit('arena_update', {
      players: getPublicArenaPlayers(),
      total: arenaRoom.total,
      phase: arenaRoom.phase,
      timeLeft: arenaRoom.timeLeft
    });

    if (arenaRoom.phase === 'waiting' && arenaRoom.players.size >= 1 && !arenaRoom.timer) {
      startArenaCountdown();
    }
  });

  socket.on('disconnect', () => {
    const user = users.get(socket.id);
    if (user) {
      // remove from rooms if needed
      users.delete(socket.id);
    }
    console.log('Disconnected:', socket.id);
  });
});

// ========== Crash logic ==========
function startCrashRound() {
  if (crashRoom.phase !== 'waiting') return;
  crashRoom.phase = 'flying';
  crashRoom.multi = 1.00;
  crashRoom.crashPoint = 1.2 + Math.random() * 7;
  crashRoom.roundId++;
  crashRoom.timer = null;

  io.to('crash').emit('crash_start', { roundId: crashRoom.roundId });

  const interval = setInterval(() => {
    crashRoom.multi += 0.01 + crashRoom.multi * 0.008;
    io.to('crash').emit('crash_multi', crashRoom.multi);

    if (crashRoom.multi >= crashRoom.crashPoint) {
      clearInterval(interval);
      crashRoom.phase = 'crashed';
      io.to('crash').emit('crash_crashed', crashRoom.multi);

      // reset after delay
      setTimeout(() => {
        crashRoom.players.clear();
        crashRoom.phase = 'waiting';
        crashRoom.multi = 1;
        io.to('crash').emit('crash_reset');
        io.to('crash').emit('crash_players', []);
      }, 4000);
    }
  }, 50);
}

// ========== Arena logic ==========
function startArenaCountdown() {
  if (arenaRoom.phase !== 'waiting') return;
  arenaRoom.phase = 'countdown';
  arenaRoom.timeLeft = 20;
  arenaRoom.roundId++;

  io.to('arena').emit('arena_countdown_start', { timeLeft: 20, roundId: arenaRoom.roundId });

  arenaRoom.timer = setInterval(() => {
    arenaRoom.timeLeft--;
    io.to('arena').emit('arena_tick', arenaRoom.timeLeft);

    if (arenaRoom.timeLeft <= 0) {
      clearInterval(arenaRoom.timer);
      arenaRoom.timer = null;
      doArenaRoll();
    }
  }, 1000);
}

function doArenaRoll() {
  arenaRoom.phase = 'rolling';
  io.to('arena').emit('arena_rolling');

  // weighted random
  const players = Array.from(arenaRoom.players.entries());
  if (players.length === 0) {
    resetArena();
    return;
  }
  const total = players.reduce((s, [, p]) => s + p.amount, 0);
  let r = Math.random() * total;
  let winnerId = players[0][0];
  for (const [id, p] of players) {
    r -= p.amount;
    if (r <= 0) {
      winnerId = id;
      break;
    }
  }

  arenaRoom.winnerId = winnerId;

  // simulate roll time
  setTimeout(() => {
    const winner = arenaRoom.players.get(winnerId);
    const pot = arenaRoom.total;

    // give pot to winner
    for (const [sid, u] of users.entries()) {
      if (u.id === winnerId) {
        u.balance += pot;
        io.to(sid).emit('balance_update', u.balance);
        io.to(sid).emit('arena_you_won', pot);
        break;
      }
    }

    io.to('arena').emit('arena_result', {
      winnerId,
      winnerName: winner ? winner.username : '?',
      pot
    });

    setTimeout(() => resetArena(), 5000);
  }, 4500);
}

function resetArena() {
  arenaRoom.players.clear();
  arenaRoom.phase = 'waiting';
  arenaRoom.timeLeft = 20;
  arenaRoom.total = 0;
  arenaRoom.winnerId = null;
  arenaRoom.timer = null;
  io.to('arena').emit('arena_reset');
  io.to('arena').emit('arena_update', { players: [], total: 0, phase: 'waiting', timeLeft: 20 });
}

const PORT = process.env.PORT || 3000;
server.listen(PORT, () => {
  console.log(`GiftDiamonds server running on port ${PORT}`);
});
