#!/usr/bin/env python3
# GAMERS ARENA — Telegram bot + Mini App in one Python file
# Install: pip install aiohttp python-telegram-bot
#
# Required environment variables:
#   BOT_TOKEN   = token from BotFather
#   WEBAPP_URL  = public HTTPS URL where this app is reachable
#   PORT        = optional, defaults to 8080
#
# IMPORTANT: Telegram Mini Apps require HTTPS. Running this on Pydroid alone
# does not make it publicly reachable. Deploy this file on an HTTPS host or
# use a secure HTTPS tunnel. The bot opens the hosted Mini App.
#
# Implemented in this first build:
# - /start with PLAY GAME and CONTACT SUPPORT inline buttons
# - Telegram initData verification (no trusting a client-supplied user ID)
# - SQLite profile, copyable special ID, points, wins, losses, referrals
# - Dashboard, Arena, Connect, Invite and Leaderboard tabs
# - Connect by special ID and invitation creation
# - In-app invitation popup via polling while Mini App is open
# - Telegram invitation notification with OPEN INVITATION button if app is closed
# - Accept/deny invitations
# - Solo Tic-Tac-Toe with a clickable 3x3 board and difficulty levels
# - Bike Race with responsive canvas, steering, acceleration, obstacles and finish line
# - Riddles, audio Spelling Bee, General Knowledge, RPS, number, word, dice, math,
#   memory, mystery and emoji challenges, each with a 20-second round timer
# - SQLite profiles, points, wins/losses, invitations and leaderboard
# - Group announcements for completed game results
# - Original endless-runner game with swipe controls, coins, missions, unlocks and rewards

import asyncio
import hashlib
import hmac
import json
import logging
import os
import secrets
import sqlite3
import time
import urllib.parse
from pathlib import Path

from aiohttp import web, ClientSession
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
)
from telegram.ext import (
    Application, CommandHandler, ContextTypes
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "PASTE_BOT_TOKEN_HERE")
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://YOUR-HTTPS-HOST/")
SUPPORT_URL = "https://t.me/Gamersx_arena"
DEV_CHANNEL_URL = "https://t.me/Elior_updates"
OFFICIAL_CHANNEL_URL = "https://t.me/gamers_arena_channel"
BOT_USERNAME = os.getenv("BOT_USERNAME", "Gamersx_zone_bot").lstrip("@")
SUPPORT_CHAT_ID = os.getenv("SUPPORT_CHAT_ID", "@Gamersx_arena")
PORT = int(os.getenv("PORT", "8080"))
DB_PATH = os.getenv("DB_PATH", "gamers_arena.sqlite3")
POINTS_PER_WIN = 10
INVITE_POINTS = 10
INVITE_OPEN_SECONDS = 18

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
log = logging.getLogger("gamers-arena")

HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<meta name="theme-color" content="#081426">
<title>Gamers Arena</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
:root{--bg:#081426;--panel:#10223d;--panel2:#152d4d;--blue:#2478f2;--text:#f4f7ff;--muted:#9db0ca;--green:#23bd78;--red:#ef6262}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at top,#142e52 0,#081426 48%);color:var(--text);font-family:Arial,sans-serif;min-height:100vh;padding-bottom:88px}
button,input{font:inherit}button{border:0;cursor:pointer;color:white}
.top{padding:20px 17px 8px;display:flex;justify-content:space-between;align-items:center}
.brand{font-size:20px;font-weight:900;letter-spacing:.4px}.tag{font-size:11px;color:#9fc4ff;background:#153a69;padding:7px 10px;border-radius:20px}
main{padding:10px 15px 20px;max-width:680px;margin:auto}
.page{display:none}.page.active{display:block}
.hero{background:linear-gradient(135deg,#1672ef,#1450b6);padding:21px;border-radius:22px;box-shadow:0 14px 35px #00132c80}
.smallcap{font-size:11px;letter-spacing:1.4px;color:#d9e8ff;font-weight:bold}.bigpoints{font-size:39px;font-weight:900;margin:7px 0}
.stats{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px}
.stat{background:#ffffff18;border:1px solid #ffffff20;border-radius:14px;padding:12px}.stat b{display:block;font-size:22px;margin-top:5px}.stat span{font-size:12px;color:#d7e5ff}
.panel{background:var(--panel);border:1px solid #ffffff0d;border-radius:18px;padding:16px;margin-top:13px}
.section-title{font-size:18px;font-weight:800;margin:18px 2px 10px}
.idrow{display:flex;align-items:center;justify-content:space-between;gap:10px;background:#0b1b31;border-radius:13px;padding:13px;margin-top:12px}
.idvalue{font-weight:900;letter-spacing:1px;overflow-wrap:anywhere}.copy{background:#245b9e;padding:9px 12px;border-radius:10px;font-weight:bold}
.muted{color:var(--muted);font-size:13px;line-height:1.5}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:11px}
.game{background:linear-gradient(145deg,#17385f,#10213a);border:1px solid #ffffff12;border-radius:17px;padding:15px;text-align:left;min-height:116px}
.game .emoji{font-size:29px;display:block;margin-bottom:9px}.game b{font-size:14px}.game small{display:block;color:#a9bfdc;margin-top:5px}
.primary{background:var(--blue);border-radius:13px;padding:13px 16px;font-weight:800;width:100%;margin-top:10px}
.secondary{background:#203b5d;border-radius:13px;padding:12px 14px;font-weight:700}
.danger{background:#74333d;border-radius:12px;padding:12px;font-weight:bold}
input{width:100%;background:#08192d;border:1px solid #345071;color:white;padding:14px;border-radius:12px;outline:none;margin:8px 0}
.row{display:flex;gap:9px;align-items:center}.row>*{flex:1}
.bottom{position:fixed;bottom:0;left:0;right:0;background:#09182beF;backdrop-filter:blur(14px);border-top:1px solid #ffffff15;display:flex;justify-content:space-around;padding:9px 4px calc(9px + env(safe-area-inset-bottom));z-index:10}
.nav{background:transparent;color:#91a7c4;font-size:10px;display:flex;flex-direction:column;align-items:center;gap:4px;padding:4px 5px;min-width:52px}.nav .ico{font-size:20px}.nav.active{color:#69a8ff}
.back{background:transparent;color:#b9d3f7;font-weight:bold;padding:8px 0;margin:0 0 7px}
.board{position:relative;display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:14px auto;max-width:330px}
.cell{aspect-ratio:1;background:#183656;border:1px solid #ffffff18;border-radius:15px;font-size:48px;font-weight:900;color:white}.cell.winning{background:#176b55;box-shadow:0 0 0 2px #45e0a0}.arcade-board{display:grid;gap:5px;max-width:360px;margin:14px auto}.c4-board{grid-template-columns:repeat(7,1fr);background:#17539a;padding:8px;border-radius:14px}.c4-cell{aspect-ratio:1;border-radius:50%;background:#07172a;border:2px solid #ffffff22;font-size:0}.c4-cell.red{background:#f05b58}.c4-cell.yellow{background:#ffd34f}.rack{display:flex;flex-wrap:wrap;gap:7px;margin:12px 0}.rack button{background:#e8d6a5;color:#182338;border-radius:9px;padding:12px;font-size:20px;font-weight:900;min-width:38px}.rack button.used{opacity:.25}.fruit-canvas{width:100%;height:420px;display:block;background:linear-gradient(#83c9e9,#d9f2ff);border-radius:16px;touch-action:none}.rebus-clue{display:flex;align-items:center;justify-content:center;gap:14px;font-size:52px;padding:20px 6px;flex-wrap:wrap}.rebus-part{background:#183656;border-radius:14px;padding:10px 14px}
.levels{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.level{background:#203b5d;padding:12px 5px;border-radius:12px;font-weight:bold}.level.selected{background:#176fe8}
.invitebox{border:1px solid #3b6594;background:#0c1e35;border-radius:15px;padding:14px;margin:10px 0}
.toast{position:fixed;top:14px;left:5%;width:90%;z-index:30;background:#1a3a60;border:1px solid #6ca9f9;border-radius:14px;padding:14px;box-shadow:0 10px 35px #0009;display:none}
.toast.show{display:block}.toast button{margin-top:8px}
#raceCanvas{width:100%;height:440px;background:#294e3a;border-radius:16px;display:block;touch-action:none;border:2px solid #527b60}
.race-controls{display:grid;grid-template-columns:1fr 1fr;gap:9px;margin-top:10px}
.control{padding:19px 8px;border-radius:15px;font-size:14px;font-weight:900;touch-action:none;user-select:none}
.steer{background:#24558b}.accelerate{background:#16834d}.brake{background:#a33b36}
.leader{display:grid;grid-template-columns:34px 1fr auto;gap:9px;align-items:center;padding:12px 4px;border-bottom:1px solid #ffffff12}
.rank{background:#1c3e65;border-radius:10px;text-align:center;padding:8px;font-weight:bold}.leader small{color:var(--muted)}
.hidden{display:none!important}
#runnerPage{position:fixed;inset:0;z-index:50;background:#071323;overflow:auto;padding:env(safe-area-inset-top) 12px env(safe-area-inset-bottom)}
.runner-head{display:flex;justify-content:space-between;align-items:center;padding:8px 4px}.runner-card{background:linear-gradient(145deg,#17385f,#0d1c31);border:1px solid #ffffff18;border-radius:17px;padding:14px;margin:10px 0}
#runnerCanvas{width:100%;height:min(66vh,620px);display:block;background:#8bc5dc;border-radius:16px;touch-action:none}
.runner-actions{display:grid;grid-template-columns:1fr 1fr;gap:8px}.runner-actions button{padding:13px;border-radius:12px;background:#1c4775;font-weight:800}
.runner-menu{display:grid;grid-template-columns:repeat(2,1fr);gap:9px}.runner-menu button{padding:14px 8px;border-radius:13px;background:#1b3b60;font-weight:800}
.runner-small{font-size:12px;color:#b3c8e2}.runner-stat{display:inline-block;margin-right:12px;font-weight:900}
</style>
</head>
<body>
<div class="top"><div class="brand">🎮 GAMERS ARENA</div><div class="tag">PLAY • CONNECT • WIN</div></div>
<div id="toast" class="toast"></div>
<main>
<section id="dashboard" class="page active">
  <div class="hero">
    <div class="smallcap">TOTAL GAME POINTS</div><div id="points" class="bigpoints">0</div>
    <div class="stats">
      <div class="stat"><span>Games won</span><b id="wins">0</b></div>
      <div class="stat"><span>Games lost</span><b id="losses">0</b></div>
    </div>
  </div>
  <div class="panel">
    <div class="smallcap">YOUR SPECIAL USER ID</div>
    <div class="idrow"><div id="specialId" class="idvalue">Loading...</div><button class="copy" onclick="copyId()">COPY</button></div>
    <div class="muted" style="margin-top:9px">Keep this ID. Friends can use it to connect with you and send game invitations.</div>
  </div>
  <div class="panel"><b>Welcome to Gamers Arena!</b><p class="muted">Challenge friends, play exciting games, improve your scores and climb the leaderboard. Play solo or connect with another player. Every qualifying win earns 10 game points.</p><div class="row" style="margin-top:12px"><a class="secondary" href="https://t.me/Elior_updates" target="_blank" rel="noopener">🛠️ Dev Channel</a><a class="secondary" href="https://t.me/gamers_arena_channel" target="_blank" rel="noopener">📢 Official Channel</a></div></div>
</section>

<section id="arena" class="page">
  <button class="back" onclick="go('dashboard')">← Back to Dashboard</button>
  <h2>Arena</h2><p class="muted">Choose a game. Play against the computer or open Connect to challenge a friend.</p>
  <div class="grid" id="gamesGrid"></div>
</section>

<section id="connect" class="page">
  <button class="back" onclick="go('dashboard')">← Back to Dashboard</button>
  <h2>Connect with a player</h2>
  <p class="muted">Enter your friend's Special User ID. If the ID exists, you can choose a game and send an invitation.</p>
  <input id="targetId" placeholder="Enter Special User ID">
  <button class="primary" onclick="lookupPlayer()">CONNECT</button>
  <div id="connectResult"></div>
</section>

<section id="invite" class="page">
  <button class="back" onclick="go('dashboard')">← Back to Dashboard</button>
  <h2>Invite friends</h2>
  <div class="panel"><b>Earn 10 points for each qualifying invited friend.</b><p class="muted">Share your personal invite link with friends.</p>
  <input id="inviteLink" readonly>
  <button class="primary" onclick="shareInvite()">SHARE INVITE LINK</button></div>
  <div class="panel"><div class="smallcap">SUCCESSFUL INVITES</div><div id="inviteCount" class="bigpoints">0</div></div>
</section>

<section id="leaderboard" class="page">
  <button class="back" onclick="go('dashboard')">← Back to Dashboard</button>
  <h2>Leaderboard</h2><p class="muted">Players are ranked by total games won, highest first.</p>
  <div class="panel" id="leaderboardList">Loading leaderboard...</div>
</section>

<section id="game" class="page">
  <button class="back" onclick="go('dashboard')">← Back to Dashboard</button>
  <div id="gameContent"></div>
</section>

<section id="runnerPage" class="hidden">
 <div class="runner-head"><b>🏃 ARENA RUNNER</b><button class="secondary" onclick="runnerExit()">✕ EXIT</button></div>
 <div id="runnerMenu" class="runner-card">
  <h2>Endless Run</h2><p class="muted">Run as far as you can. Swipe to change lanes, jump and slide. Collect coins and complete missions.</p>
  <div class="runner-card"><span class="runner-stat">🪙 <span id="menuCoins">0</span></span><span class="runner-stat">🏆 Best: <span id="menuBest">0</span></span></div>
  <div class="runner-menu"><button onclick="runnerStart()">▶ PLAY</button><button onclick="runnerShow('missions')">🎯 MISSIONS</button><button onclick="runnerShow('characters')">🧍 CHARACTERS</button><button onclick="runnerShow('upgrades')">⚡ UPGRADES</button><button onclick="runnerShow('rewards')">🎁 REWARDS</button><button onclick="runnerExit()">↩ GAME ZONE</button></div>
  <p class="runner-small">Original Gamers Arena runner. New missions and rewards are saved on this device.</p>
 </div>
 <div id="runnerSub" class="runner-card hidden"></div>
 <div id="runnerPlay" class="hidden"><div class="runner-head"><span>🏆 <b id="runScore">0</b></span><span>🪙 <b id="runCoins">0</b></span><span>BEST <b id="runBest">0</b></span></div><canvas id="runnerCanvas" width="420" height="700"></canvas><p class="runner-small">Swipe ↑ jump · ↓ slide · ← → change lane</p></div>
 <div id="runnerResult" class="runner-card hidden"></div>
</section>
<section id="race" class="page">
  <button class="back" onclick="stopRace();go('dashboard')">← Back to Dashboard</button>
  <h2>🏍️ Bike Race</h2>
  <div class="panel"><div class="row"><div><span class="muted">SPEED</span><b id="speed" style="display:block;font-size:22px">0 km/h</b></div><div><span class="muted">DISTANCE</span><b id="distance" style="display:block;font-size:22px">0 / 500 m</b></div></div><p class="muted">Use LEFT and RIGHT to avoid obstacles. Hold ACCELERATE to move faster. Reach 500 m to finish.</p></div>
  <canvas id="raceCanvas" width="360" height="520"></canvas>
  <div class="race-controls">
    <button class="control steer" id="leftBtn">⬅ LEFT</button>
    <button class="control steer" id="rightBtn">RIGHT ➡</button>
    <button class="control accelerate" id="gasBtn">⚡ ACCELERATE</button>
    <button class="control brake" id="brakeBtn">BRAKE</button>
  </div>
  <button class="primary" onclick="startRace()">RESTART RACE</button>
</section>
</main>
<nav class="bottom">
<button class="nav active" data-page="dashboard" onclick="go('dashboard')"><span class="ico">⌂</span>Dashboard</button>
<button class="nav" data-page="arena" onclick="go('arena')"><span class="ico">⚔️</span>Arena</button>
<button class="nav" data-page="connect" onclick="go('connect')"><span class="ico">👥</span>Connect</button>
<button class="nav" data-page="invite" onclick="go('invite')"><span class="ico">🎁</span>Invite</button>
<button class="nav" data-page="leaderboard" onclick="go('leaderboard')"><span class="ico">🏆</span>Leaderboard</button>
</nav>
<script>
const tg=window.Telegram?.WebApp; if(tg){tg.ready();tg.expand();tg.setHeaderColor('#081426');tg.setBackgroundColor('#081426')}
const initData=tg?.initData||'';
let profile=null,selectedTarget=null,currentGame=null,level='easy',tttBoard=Array(9).fill(''),tttTurn='X',tttBusy=false;
const games=[
 ['Tic-Tac-Toe','❎','Playable now'],['Bike Race','🏍️','Playable now'],['Endless Run','🏃','Swipe to run forever'],
 ['Riddles','🧩','20-second challenge'],
 ['General Knowledge','🧠','20-second quiz'],['Rock Paper Scissors','✊','Play a round'],
 ['Guess the Number','🔢','Find the number'],['Word Puzzle','🔤','Unscramble it'],
 ['Dice Game','🎲','Roll to win'],['Math Challenge','➗','Solve quickly'],
 ['Memory Challenge','🧠','Remember the sequence'],['Mystery Challenge','🕵️','Solve the clue'],
 ['Guess the Word','🧩','Solve picture clues'],['Connect Four','🔴','Play against the computer'],['Scrabble','🔠','Build a word with letter tiles'],['Fruit Slice','🍉','Swipe to slice the fruit']
];
function go(page){document.querySelectorAll('.page').forEach(p=>p.classList.remove('active'));document.getElementById(page).classList.add('active');document.querySelectorAll('.nav').forEach(n=>n.classList.toggle('active',n.dataset.page===page));if(page==='leaderboard')loadLeaderboard();if(page==='invite')loadInvites();if(page==='dashboard')loadProfile();window.scrollTo(0,0)}
function toast(msg){const t=document.getElementById('toast');t.innerHTML=msg;t.classList.add('show');setTimeout(()=>t.classList.remove('show'),9000)}
async function api(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:{'Content-Type':'application/json','X-Telegram-Init-Data':initData},body:body?JSON.stringify(body):undefined});const d=await r.json();if(!r.ok)throw Error(d.error||'Request failed');return d}
function showError(e){toast('⚠️ '+e.message)}
async function loadProfile(){try{profile=await api('/api/profile');document.getElementById('points').textContent=profile.points;document.getElementById('wins').textContent=profile.wins;document.getElementById('losses').textContent=profile.losses;document.getElementById('specialId').textContent=profile.special_id;document.getElementById('inviteLink').value=profile.invite_link}catch(e){showError(e)}}
async function copyId(){try{await navigator.clipboard.writeText(profile.special_id);toast('Special User ID copied!')}catch(e){if(tg?.showPopup)tg.showPopup({message:'Your ID: '+profile.special_id});else toast('Your ID: '+profile.special_id)}}
function renderGames(){document.getElementById('gamesGrid').innerHTML=games.map((g,i)=>`<button class="game" onclick="chooseGame(${i})"><span class="emoji">${g[1]}</span><b>${g[0]}</b><small>${g[2]}</small></button>`).join('')}
function chooseGame(i){const g=games[i];if(g[0]==='Endless Run'){runnerOpen();return}if(g[0]==='Tic-Tac-Toe'){startTicTacToe();return}if(g[0]==='Bike Race'){go('race');startRace();return}if(g[0]==='Connect Four'){startConnectFour();return}if(g[0]==='Scrabble'){startScrabble();return}if(g[0]==='Fruit Slice'){startFruitSlice();return}startMiniGame(g[0]);}
function startTicTacToe(){currentGame='Tic-Tac-Toe';tttBoard=Array(9).fill('');tttTurn='X';tttBusy=false;go('game');document.getElementById('gameContent').innerHTML=`<h2>❎ Tic-Tac-Toe</h2><p class="muted">Choose your difficulty.</p><div class="levels"><button class="level selected" onclick="setLevel('easy',this)">Easy</button><button class="level" onclick="setLevel('hard',this)">Hard</button><button class="level" onclick="setLevel('difficult',this)">Difficult</button></div><p class="muted" id="tttStatus">You are X. Tap a square to play.</p><div class="board" id="tttBoard"></div><p class="muted">A new round starts automatically after each result.</p>`;drawBoard()}
function setLevel(l,el){level=l;document.querySelectorAll('.level').forEach(x=>x.classList.remove('selected'));el.classList.add('selected')}
function drawBoard(winLine=[]){const el=document.getElementById('tttBoard');if(!el)return;const cells=tttBoard.map((v,i)=>`<button class="cell ${winLine.includes(i)?'winning':''}" onclick="tttMove(${i})">${v}</button>`).join('');let line='';if(winLine.length===3){const a=winLine[0],b=winLine[2],x1=50+(a%3)*100,y1=50+Math.floor(a/3)*100,x2=50+(b%3)*100,y2=50+Math.floor(b/3)*100;line=`<svg viewBox="0 0 300 300" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none;overflow:visible"><line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="#ff5c65" stroke-width="9" stroke-linecap="round"/></svg>`}el.innerHTML=cells+line}
function winningLine(b){for(const line of [[0,1,2],[3,4,5],[6,7,8],[0,3,6],[1,4,7],[2,5,8],[0,4,8],[2,4,6]]){const [a,c,d]=line;if(b[a]&&b[a]===b[c]&&b[a]===b[d])return line}return null}
function winner(b){const line=winningLine(b);if(line)return b[line[0]];return b.every(Boolean)?'draw':null}
async function tttMove(i){if(tttBusy||tttBoard[i]||winner(tttBoard))return;tttBoard[i]='X';drawBoard();let w=winner(tttBoard);if(w){await finishTtt(w);return}tttBusy=true;document.getElementById('tttStatus').textContent='Computer is thinking...';setTimeout(async()=>{const m=computerMove(tttBoard,level);if(m>=0)tttBoard[m]='O';drawBoard();tttBusy=false;w=winner(tttBoard);if(w)await finishTtt(w);else document.getElementById('tttStatus').textContent='Your turn.'},450)}
function computerMove(b,l){let empt=b.map((v,i)=>v?null:i).filter(v=>v!==null);if(l==='easy'){if(Math.random()<.38)return empt[Math.floor(Math.random()*empt.length)]}
function find(mark){for(const i of empt){let x=b.slice();x[i]=mark;if(winner(x)===mark)return i}return -1}
let m=find('O');if(m<0&&l!=='easy')m=find('X');if(m<0&&l==='difficult'&&!b[4])m=4;if(m<0&&empt.includes(4))m=4;if(m<0)m=empt[Math.floor(Math.random()*empt.length)];return m}
async function finishTtt(w){tttBusy=true;const line=winningLine(tttBoard)||[];drawBoard(line);let msg=w==='X'?'You won! +10 points':w==='O'?'Computer won this round.':'It is a draw.';document.getElementById('tttStatus').textContent=msg;try{await api('/api/result',{game:'Tic-Tac-Toe',outcome:w==='X'?'win':w==='O'?'loss':'draw',opponent:'Computer'});await loadProfile();toast(msg)}catch(e){showError(e)}setTimeout(()=>{if(currentGame!=='Tic-Tac-Toe')return;tttBoard=Array(9).fill('');tttBusy=false;drawBoard();document.getElementById('tttStatus').textContent='New round! You are X. Tap a square.'},1700)}
async function lookupPlayer(){const id=document.getElementById('targetId').value.trim();const box=document.getElementById('connectResult');box.innerHTML='';try{const p=await api('/api/lookup',{special_id:id});selectedTarget=p;box.innerHTML=`<div class="invitebox"><b>Connected successfully!</b><p class="muted">Player ID: ${p.special_id}</p><p class="muted">Choose a game to invite this player.</p><div class="grid">${games.map(g=>`<button class="game" onclick="sendInvite('${g[0]}')"><span class="emoji">${g[1]}</span><b>${g[0]}</b></button>`).join('')}</div></div>`}catch(e){box.innerHTML='<p class="muted">Player not found. Check the Special User ID.</p>'}}
async function sendInvite(game){try{let r=await api('/api/invite',{target_id:selectedTarget.special_id,game});toast('Invitation sent!');}catch(e){showError(e)}}
async function loadLeaderboard(){try{let r=await api('/api/leaderboard');document.getElementById('leaderboardList').innerHTML=r.players.length?r.players.map((p,i)=>`<div class="leader"><div class="rank">${i+1}</div><div><b>${p.special_id}</b><br><small>${p.wins} wins · ${p.losses} losses</small></div><b>${p.points} pts</b></div>`).join(''):'No players yet.'}catch(e){showError(e)}}
async function loadInvites(){try{let r=await api('/api/invites');document.getElementById('inviteCount').textContent=r.count}catch(e){showError(e)}}
function shareInvite(){if(!profile)return;const link=profile.invite_link;if(tg?.openTelegramLink)tg.openTelegramLink('https://t.me/share/url?url='+encodeURIComponent(link)+'&text='+encodeURIComponent('Join me on Gamers Arena!'));else navigator.clipboard.writeText(link).then(()=>toast('Invite link copied'))}
async function poll(){try{let r=await api('/api/state');if(r.invitation){const x=r.invitation;toast(`<b>🎮 ${x.from_id} invited you to play ${x.game}!</b><br><button class="primary" onclick="answerInvite(${x.id},'accept')">AGREE</button><button class="secondary" onclick="answerInvite(${x.id},'deny')">DENY</button>`)} }catch(e){}}
async function answerInvite(id,answer){try{let r=await api('/api/invitation/respond',{invite_id:id,answer});document.getElementById('toast').classList.remove('show');if(answer==='accept'){toast('Invitation accepted! Game room is ready.');go('arena')}else toast('Invitation declined.')}catch(e){showError(e)}}
// All short solo games use a visible 20-second round timer.
let miniTimer=null,miniSeconds=20,miniGameName='',miniAnswer='',miniFinished=false,miniSecret='';
const riddles=[
 {q:'What has keys but cannot open locks?',a:'piano'},
 {q:'What gets wetter the more it dries?',a:'towel'},
 {q:'What has a face and two hands but no arms or legs?',a:'clock'},
 {q:'What can travel around the world while staying in one corner?',a:'stamp'}
];
const knowledge=[
 {q:'Which planet is known as the Red Planet?',o:['Venus','Mars','Jupiter'],a:1},
 {q:'How many sides does a hexagon have?',o:['5','6','8'],a:1},
 {q:'What is the capital of Japan?',o:['Seoul','Tokyo','Beijing'],a:1},
 {q:'Which gas do plants absorb?',o:['Oxygen','Carbon dioxide','Hydrogen'],a:1}
];
const wordBank=['PLANET','GARDEN','PYTHON','PUZZLE','ORANGE','BRIDGE'];
function shuffleWord(w){let a=w.split('');for(let i=a.length-1;i>0;i--){let j=Math.floor(Math.random()*(i+1));[a[i],a[j]]=[a[j],a[i]]}if(a.join('')===w)a.reverse();return a.join('')}
function startMiniGame(name){miniGameName=name;currentGame=name;miniFinished=false;miniSeconds=20;clearInterval(miniTimer);go('game');const box=document.getElementById('gameContent');let html=`<h2>${games.find(x=>x[0]===name)?.[1]||'🎮'} ${name}</h2><div class="panel"><b>Time left: <span id="miniTime">20</span>s</b><div style="height:8px;background:#263f5d;border-radius:8px;margin-top:8px;overflow:hidden"><div id="miniBar" style="height:8px;width:100%;background:#31b77b"></div></div></div><div id="miniQuestion" class="panel"></div><div id="miniFeedback" class="muted" style="margin-top:10px"></div><button class="secondary" onclick="startMiniGame('${name}')">New round</button>`;box.innerHTML=html;
 const q=document.getElementById('miniQuestion');
 if(name==='Riddles'){let x=riddles[Math.floor(Math.random()*riddles.length)];miniAnswer=x.a;q.innerHTML=`<h3>Solve this riddle</h3><p>${x.q}</p><input id="miniInput" placeholder="Your answer"><button class="primary" onclick="checkTextAnswer()">SUBMIT</button>`}
 else if(name==='Spelling Bee'){miniAnswer=wordBank[Math.floor(Math.random()*wordBank.length)].toLowerCase();q.innerHTML=`<h3>🎧 Listen carefully</h3><p class="muted">The word will be spoken aloud. It will not be displayed.</p><button class="primary" onclick="speakBeeWord()">🔊 PLAY WORD</button><input id="miniInput" autocomplete="off" placeholder="Type the word you heard"><button class="primary" onclick="checkTextAnswer()">SUBMIT SPELLING</button>`;setTimeout(speakBeeWord,250)}
 else if(name==='General Knowledge'){let x=knowledge[Math.floor(Math.random()*knowledge.length)];miniAnswer=String(x.a);q.innerHTML=`<h3>${x.q}</h3>${x.o.map((v,i)=>`<button class="primary" onclick="checkChoice('${i}')">${v}</button>`).join('')}`}
 else if(name==='Rock Paper Scissors'){q.innerHTML='<h3>Choose your move</h3><div class="grid"><button class="game" onclick="playRPS(\'Rock\')">✊ Rock</button><button class="game" onclick="playRPS(\'Paper\')">✋ Paper</button><button class="game" onclick="playRPS(\'Scissors\')">✌️ Scissors</button></div>'}
 else if(name==='Guess the Number'){miniSecret=String(1+Math.floor(Math.random()*10));q.innerHTML='<h3>Guess a number from 1 to 10</h3><input id="miniInput" type="number" min="1" max="10" placeholder="Your guess"><button class="primary" onclick="checkNumber()">GUESS</button>'}
 else if(name==='Word Puzzle'||name==='Word Game'){let w=wordBank[Math.floor(Math.random()*wordBank.length)];miniAnswer=w.toLowerCase();q.innerHTML=`<h3>${name==='Word Puzzle'?'Unscramble this word':'Find the correct word'}</h3><div style="font-size:28px;font-weight:900;letter-spacing:5px;text-align:center;padding:16px">${shuffleWord(w)}</div><input id="miniInput" placeholder="Your answer"><button class="primary" onclick="checkTextAnswer()">SUBMIT</button>`}
 else if(name==='Dice Game'){q.innerHTML='<h3>Roll your die. Get a higher number than the computer.</h3><button class="primary" onclick="rollDice()">🎲 ROLL DICE</button>'}
 else if(name==='Math Challenge'){let a=2+Math.floor(Math.random()*18),b=2+Math.floor(Math.random()*12);miniAnswer=String(a+b);q.innerHTML=`<h3>What is ${a} + ${b}?</h3><input id="miniInput" type="number" placeholder="Your answer"><button class="primary" onclick="checkTextAnswer()">SUBMIT</button>`}
 else if(name==='Memory Challenge'){let seq=Array.from({length:4},()=>1+Math.floor(Math.random()*9));miniAnswer=seq.join('');q.innerHTML=`<h3>Remember these numbers</h3><div id="memorySequence" style="font-size:34px;text-align:center;font-weight:900;padding:18px">${seq.join('  ')}</div><p class="muted">The numbers will disappear shortly.</p>`;setTimeout(()=>{let el=document.getElementById('memorySequence');if(el&& !miniFinished)el.innerHTML=`<input id="miniInput" placeholder="Enter all 4 digits" inputmode="numeric"><button class="primary" onclick="checkTextAnswer()">SUBMIT</button>`},1800)}
 else if(name==='Mystery Challenge'){miniAnswer='shadow';q.innerHTML='<h3>I follow you in the light but disappear in the dark. What am I?</h3><input id="miniInput" placeholder="Solve the mystery"><button class="primary" onclick="checkTextAnswer()">SUBMIT</button>'}
 else if(name==='Guess the Word'||name==='Emoji Guessing'){const clues=[{a:'tablecloth',x:'🪑',y:'🧵',hint:'A piece of fabric placed over a table'},{a:'sunflower',x:'☀️',y:'🌻',hint:'A tall yellow flower'},{a:'starfish',x:'⭐',y:'🐟',hint:'A sea creature shaped like a star'},{a:'rainbow',x:'🌧️',y:'☀️',hint:'A colourful arc in the sky'},{a:'football',x:'👣',y:'⚽',hint:'A sport played by kicking a ball'},{a:'bookshelf',x:'📚',y:'🪵',hint:'Furniture used to store books'},{a:'cupcake',x:'☕',y:'🍰',hint:'A small individual cake'}];let x=clues[Math.floor(Math.random()*clues.length)];miniAnswer=x.a;q.innerHTML=`<h3>Look at the picture clues. What word do they make?</h3><div class="rebus-clue"><span class="rebus-part">${x.x}</span><b>+</b><span class="rebus-part">${x.y}</span></div><p class="muted" style="text-align:center">${x.hint}</p><input id="miniInput" placeholder="Type the word"><button class="primary" onclick="checkTextAnswer()">SUBMIT</button>`}
 startMiniTimer();}
// CONNECT FOUR: a complete 7-column, 6-row game against a simple computer opponent.
let c4Board=[],c4Busy=false,c4Over=false;
function startConnectFour(){currentGame='Connect Four';c4Board=Array.from({length:6},()=>Array(7).fill(0));c4Busy=false;c4Over=false;go('game');document.getElementById('gameContent').innerHTML='<h2>🔴 Connect Four</h2><p class="muted">You are red. Tap a column to drop a disc. Connect four in a row, column or diagonal before the computer.</p><div id="c4Status" class="panel">Your turn — red.</div><div id="c4Board" class="arcade-board c4-board"></div><button class="secondary" onclick="startConnectFour()">Restart game</button>';drawC4()}
function drawC4(){const el=document.getElementById('c4Board');if(!el)return;el.innerHTML=Array.from({length:42},(_,i)=>{const r=Math.floor(i/7),c=i%7;return `<button class="c4-cell ${c4Board[r][c]===1?'red':c4Board[r][c]===2?'yellow':''}" onclick="c4Drop(${c})" aria-label="Drop in column ${c+1}"></button>`}).join('')}
function c4Place(col,player){for(let r=5;r>=0;r--)if(!c4Board[r][col]){c4Board[r][col]=player;return true}return false}
function c4Winner(){for(let r=0;r<6;r++)for(let c=0;c<7;c++){let p=c4Board[r][c];if(!p)continue;for(const [dr,dc] of [[0,1],[1,0],[1,1],[1,-1]]){let ok=true;for(let k=1;k<4;k++){let rr=r+dr*k,cc=c+dc*k;if(rr<0||rr>=6||cc<0||cc>=7||c4Board[rr][cc]!==p){ok=false;break}}if(ok)return p}}return c4Board[0].every(Boolean)?3:0}
async function c4Finish(player){if(c4Over)return;c4Over=true;c4Busy=true;const msg=player===1?'You connected four! +10 points':player===2?'Computer connected four. Try again!':'The board is full. It is a draw.';document.getElementById('c4Status').textContent=msg;toast(msg);try{await api('/api/result',{game:'Connect Four',outcome:player===1?'win':player===2?'loss':'draw',opponent:'Computer'});await loadProfile()}catch(e){showError(e)} }
function c4Drop(col){if(c4Busy||c4Over||c4Board[0][col])return;c4Place(col,1);drawC4();let w=c4Winner();if(w){c4Finish(w);return}c4Busy=true;document.getElementById('c4Status').textContent='Computer is choosing...';setTimeout(()=>{let legal=[];for(let c=0;c<7;c++)if(!c4Board[0][c])legal.push(c);if(legal.length){let choice=legal[Math.floor(Math.random()*legal.length)];c4Place(choice,2)}drawC4();c4Busy=false;w=c4Winner();if(w)c4Finish(w);else document.getElementById('c4Status').textContent='Your turn — red.'},450)}

// SCRABBLE-style letter rack: select seven tiles and submit a valid word.
const scrabbleValues={A:1,B:3,C:3,D:2,E:1,F:4,G:2,H:4,I:1,J:8,K:5,L:1,M:3,N:1,O:1,P:3,Q:10,R:1,S:1,T:1,U:1,V:4,W:4,X:8,Y:4,Z:10};
const scrabbleWords=new Set('ABOUT ABOVE ACT AFTER AGAIN AIR ALSO AREA BACK BALL BANK BARK BASE BATH BEAR BEAT BELL BEST BIRD BLUE BOAT BODY BOOK BOTH BOWL BOY BREAD BREAK BRING BROAD BROWN BUILD BUS BUT CALL CAME CAMP CARD CARE CASE CITY CLAP CLASS CLEAN CLEAR CLIMB CLOCK CLOSE CLOUD COAT COLD COME COOK COOL CORN COST COW DARK DATE DAY DEAL DEAR DEEP DESK DOOR DOWN DRAW DREAM DRIVE EACH EARTH EAST EASY EAT EDGE EGG EIGHT ELSE EVEN EVER FACE FACT FAIR FALL FAMILY FARM FAST FEAR FEEL FEET FILE FILL FIND FINE FIRE FISH FIVE FOOD FOOT FORM FOUR FREE FROM FULL GAME GARDEN GAVE GEAR GET GIRL GIVE GLAD GOAL GOAT GOLD GOOD GRAY GREAT GREEN GROW HALF HAND HARD HAVE HEAD HEAR HEAT HELP HERE HIGH HILL HOME HOPE HOUR IDEA INTO IRON ITEM JOIN JUMP JUST KEEP KIND KING KITE KNEW KNOW LAKE LAND LAST LATE LEAD LEAF LEARN LEFT LESS LIFE LIFT LIKE LINE LIST LIVE LONG LOOK LOVE MADE MAIN MAKE MANY MARK MEAN MEET MIND MINE MISS MORE MOST MOVE MUCH NAME NEAR NEED NEVER NEWS NEXT NICE NIGHT NINE NOTE ONCE ONLY OPEN ORANGE OTHER PAGE PAID PAIN PAIR PARK PART PASS PAST PATH PLAY POINT POOL POOR POST RAIN READ REAL REST RICE RICH RIDE RING ROAD ROCK ROLE ROOM ROOT ROSE RULE SAFE SAID SAME SAND SAVE SEAT SEEN SELF SELL SEND SENT SHIP SHOE SHOP SHOW SIDE SIGN SING SITE SIZE SKIN SLOW SNOW SOFT SOLD SOME SONG SOON STAR START STAY STEP STOP SUCH SURE TAKE TALK TALL TEAM TELL TEND TEST THAN THAT THEM THEN THIN THIS TIME TINY TOLD TONE TOOL TREE TRIP TRUE TURN TYPE UNIT UPON USED USER VERY VIEW WAIT WAKE WALK WALL WANT WARM WASH WAVE WAYS WEAR WEEK WELL WENT WEST WHAT WHEN WIDE WIFE WILD WILL WIND WINE WING WISH WITH WOOD WORD WORK YEAR YOUR ZERO'.split(' '));
let scrRack=[],scrSelected=[],scrScore=0;
function startScrabble(){currentGame='Scrabble';scrScore=0;newScrabbleRack();go('game');document.getElementById('gameContent').innerHTML='<h2>🔠 Scrabble</h2><div class="panel"><b>Build a word using your seven letter tiles.</b><p class="muted">Select letters, then submit a word. Longer and higher-value words score more points.</p><b id="scrScore">Score: 0</b></div><div id="scrWord" class="panel" style="font-size:26px;letter-spacing:5px;min-height:55px">Your word</div><div id="scrRack" class="rack"></div><button class="primary" onclick="submitScrabble()">PLAY WORD</button><button class="secondary" onclick="newScrabbleRack()">Clear / New letters</button><div id="scrFeedback" class="muted"></div>' ;drawScrabble()}
function newScrabbleRack(){const seed=['STAR','GAME','WORD','BOOK','TREE','PLAY','RAIN','FISH','HOME','ROAD','TIME','LOVE','BIRD','FIRE','WATER','CLOUD','BRAVE','PLANT','SMILE','TRAIN'][Math.floor(Math.random()*20)];const bag='AAAAAAAEEEEEEEEEEEEIIIIIIIIIOOOOOOOONNNNNNRRRRRRTTTTTTLLLLSSSSUUUUDDDGGGBBCCMMPPFFHHVVWWYYKJXQZ';scrRack=seed.split('');while(scrRack.length<7)scrRack.push(bag[Math.floor(Math.random()*bag.length)]);for(let i=scrRack.length-1;i>0;i--){let j=Math.floor(Math.random()*(i+1));[scrRack[i],scrRack[j]]=[scrRack[j],scrRack[i]]}scrSelected=[];drawScrabble()}
function drawScrabble(){const rack=document.getElementById('scrRack'),word=document.getElementById('scrWord'),score=document.getElementById('scrScore');if(!rack)return;rack.innerHTML=scrRack.map((x,i)=>`<button class="${scrSelected.includes(i)?'used':''}" onclick="selectScrTile(${i})">${x}<small style="font-size:10px">${scrabbleValues[x]}</small></button>`).join('');word.textContent=scrSelected.length?scrSelected.map(i=>scrRack[i]).join(''):'Your word';if(score)score.textContent='Score: '+scrScore}
function selectScrTile(i){if(scrSelected.includes(i))scrSelected=scrSelected.filter(x=>x!==i);else if(scrSelected.length<7)scrSelected.push(i);drawScrabble()}
async function submitScrabble(){const word=scrSelected.map(i=>scrRack[i]).join('');const fb=document.getElementById('scrFeedback');if(word.length<2){fb.textContent='Choose at least two letters.';return}if(!scrabbleWords.has(word)){fb.textContent=word+' is not in this game dictionary. Try another word.';return}const pts=[...word].reduce((n,ch)=>n+scrabbleValues[ch],0);scrScore+=pts;fb.textContent=`${word} accepted! +${pts} points. Your total is ${scrScore}.`;scrSelected=[];newScrabbleRack();drawScrabble();if(scrScore>=20){try{await api('/api/result',{game:'Scrabble',outcome:'win',opponent:'Word challenge'});await loadProfile()}catch(e){showError(e)}toast('Scrabble target reached! +10 game points.');scrScore=0;}}

// FRUIT SLICE: swipe across fruit on the canvas; avoid letting too many fall.
let fruitState=null;
function startFruitSlice(){currentGame='Fruit Slice';go('game');document.getElementById('gameContent').innerHTML='<h2>🍉 Fruit Slice</h2><div class="panel"><b>Slice 12 fruits to win.</b><p class="muted">Swipe your finger across the fruit. You can also use your mouse. Do not let 5 fruits fall.</p><b id="fruitScore">Sliced: 0 / 12 · Missed: 0 / 5</b></div><canvas id="fruitCanvas" class="fruit-canvas" width="360" height="420"></canvas><button class="secondary" onclick="startFruitSlice()">Restart game</button>';const cv=document.getElementById('fruitCanvas'),cx=cv.getContext('2d');fruitState={cv,cx,items:[],score:0,miss:0,raf:0,last:performance.now(),pointer:false,prev:null,over:false,spawn:0};cv.onpointerdown=e=>{fruitState.pointer=true;fruitState.prev=fruitPos(e)};cv.onpointerup=()=>{fruitState.pointer=false;fruitState.prev=null};cv.onpointercancel=()=>{fruitState.pointer=false;fruitState.prev=null};cv.onpointermove=e=>{if(!fruitState?.pointer||fruitState.over)return;const pos=fruitPos(e);if(fruitState.prev){for(const f of fruitState.items){if(!f.sliced&&pointSegDist(f.x,f.y,fruitState.prev,pos)<f.r+8){f.sliced=true;fruitState.score++}}}fruitState.prev=pos;drawFruit()};fruitState.raf=requestAnimationFrame(fruitLoop)}
function fruitPos(e){const r=fruitState.cv.getBoundingClientRect();return{x:(e.clientX-r.left)*fruitState.cv.width/r.width,y:(e.clientY-r.top)*fruitState.cv.height/r.height}}
function pointSegDist(px,py,a,b){const dx=b.x-a.x,dy=b.y-a.y,t=Math.max(0,Math.min(1,((px-a.x)*dx+(py-a.y)*dy)/(dx*dx+dy*dy||1)));return Math.hypot(px-(a.x+t*dx),py-(a.y+t*dy))}
function drawFruit(){if(!fruitState)return;const {cx,cv,items}=fruitState;cx.clearRect(0,0,cv.width,cv.height);for(const f of items){if(f.sliced)continue;cx.font='38px Arial';cx.textAlign='center';cx.fillText(f.emoji,f.x,f.y)}const label=document.getElementById('fruitScore');if(label)label.textContent=`Sliced: ${fruitState.score} / 12 · Missed: ${fruitState.miss} / 5`}
function fruitLoop(ts){if(!fruitState||fruitState.over)return;const f=fruitState,dt=Math.min((ts-f.last)/16.67,2);f.last=ts;f.spawn+=dt;if(f.spawn>28){f.spawn=0;f.items.push({x:35+Math.random()*290,y:420,r:22,vy:-7-Math.random()*3,vx:(Math.random()-.5)*3,emoji:['🍉','🍊','🍎','🍌','🍍','🍓'][Math.floor(Math.random()*6)],sliced:false})}for(const x of f.items){if(x.sliced)continue;x.x+=x.vx*dt;x.y+=x.vy*dt;x.vy+=.16*dt;if(x.y>445){x.sliced=true;f.miss++}}f.items=f.items.filter(x=>!x.sliced||x.y<500);drawFruit();if(f.score>=12||f.miss>=5){f.over=true;cancelAnimationFrame(f.raf);const won=f.score>=12;toast(won?'Fruit Slice complete! +10 points.':'Too many fruits fell. Try again.');api('/api/result',{game:'Fruit Slice',outcome:won?'win':'loss',opponent:'Fruit Slice'}).then(loadProfile).catch(showError);return}f.raf=requestAnimationFrame(fruitLoop)}

function startMiniTimer(){miniTimer=setInterval(()=>{if(miniFinished){clearInterval(miniTimer);return}miniSeconds--;let t=document.getElementById('miniTime'),b=document.getElementById('miniBar');if(t)t.textContent=miniSeconds;if(b)b.style.width=(miniSeconds*5)+'%';if(miniSeconds<=0){clearInterval(miniTimer);finishMini(false,'Time is up!')}} ,1000)}
function speakBeeWord(){if(!('speechSynthesis' in window)){toast('Audio pronunciation is not supported by this browser.');return}speechSynthesis.cancel();let u=new SpeechSynthesisUtterance(miniAnswer);u.lang='en-US';u.rate=.78;speechSynthesis.speak(u)}
function checkTextAnswer(){let el=document.getElementById('miniInput');if(!el)return;let v=el.value.trim().toLowerCase().replace(/[^a-z0-9]/g,'');let a=miniAnswer.toLowerCase().replace(/[^a-z0-9]/g,'');finishMini(v===a,v===a?'Correct!':'The correct answer was '+miniAnswer.toUpperCase()+'.')}
function checkChoice(v){finishMini(v===miniAnswer,v===miniAnswer?'Correct answer!':'Not quite. Try another round!')}
function checkNumber(){let v=document.getElementById('miniInput')?.value;if(String(v)===miniSecret)finishMini(true,'You guessed it!');else finishMini(false,'The number was '+miniSecret+'.')}
function playRPS(user){let opts=['Rock','Paper','Scissors'],cpu=opts[Math.floor(Math.random()*3)];let win=user===cpu?'draw':(user==='Rock'&&cpu==='Scissors')||(user==='Paper'&&cpu==='Rock')||(user==='Scissors'&&cpu==='Paper');finishMini(win,`You: ${user} · Computer: ${cpu}. ${user===cpu?'It is a draw.':win?'You win!':'Computer wins!'}`)}
function rollDice(){let a=1+Math.floor(Math.random()*6),b=1+Math.floor(Math.random()*6);finishMini(a>b,`You rolled ${a}. Computer rolled ${b}. ${a===b?'It is a draw.':a>b?'You win!':'Computer wins!'}`)}
async function finishMini(won,message){if(miniFinished)return;miniFinished=true;clearInterval(miniTimer);document.getElementById('miniFeedback').textContent=message;try{await api('/api/result',{game:miniGameName,outcome:won?'win':'loss',opponent:'Computer'});await loadProfile()}catch(e){showError(e)}}

let race={running:false,speed:0,distance:0,lane:0,road:0,obstacles:[],rivals:[],last:0,raf:0,gas:false,braking:false,ended:false};
const canvas=document.getElementById('raceCanvas'),ctx=canvas.getContext('2d');
function resizeRaceCanvas(){const dpr=Math.min(window.devicePixelRatio||1,2),rect=canvas.getBoundingClientRect();canvas.width=Math.max(320,Math.floor(rect.width*dpr));canvas.height=Math.floor(440*dpr)}
function startRace(){cancelAnimationFrame(race.raf);resizeRaceCanvas();race={running:true,speed:0,distance:0,lane:0,road:0,obstacles:[],rivals:[],last:performance.now(),raf:0,gas:false,braking:false,ended:false};for(let i=0;i<8;i++)race.obstacles.push({y:-i*170-100,lane:Math.floor(Math.random()*3)-1,type:Math.random()<.5?'rock':'rough'});for(let i=0;i<3;i++)race.rivals.push({y:-i*240-160,lane:Math.floor(Math.random()*3)-1});race.raf=requestAnimationFrame(drawRace)}
function stopRace(){race.running=false;cancelAnimationFrame(race.raf)}
function finishRace(won){if(race.ended)return;race.ended=true;stopRace();toast(won?'🏁 Finish line reached! You won +10 points.':'Race ended. Try again!');api('/api/result',{game:'Bike Race',outcome:won?'win':'loss',opponent:'Race'}).then(loadProfile).catch(showError)}
function drawRace(ts){if(!race.running)return;let dt=Math.min((ts-race.last)/16.67,2);race.last=ts;let w=canvas.width,h=canvas.height;ctx.clearRect(0,0,w,h);ctx.fillStyle='#315d40';ctx.fillRect(0,0,w,h);ctx.fillStyle='#4c4f55';ctx.fillRect(w*.12,0,w*.76,h);ctx.strokeStyle='#e7e7e7';ctx.lineWidth=Math.max(3,w*.009);ctx.setLineDash([w*.075,w*.065]);ctx.lineDashOffset=-(race.road% (w*.14));ctx.beginPath();ctx.moveTo(w*.373,0);ctx.lineTo(w*.373,h);ctx.moveTo(w*.627,0);ctx.lineTo(w*.627,h);ctx.stroke();ctx.setLineDash([]);
race.road+=race.speed*.8*dt;race.distance+=race.speed*.0045*dt;race.speed=Math.max(0,Math.min(180,race.speed));let roadX=w*.12,roadW=w*.76,laneW=roadW/3;
for(const o of race.obstacles){o.y+=race.speed*.8*dt;if(o.y>h+40){o.y=-100-Math.random()*250;o.lane=Math.floor(Math.random()*3)-1;o.type=Math.random()<.55?'rock':'rough'}let x=roadX+laneW*(o.lane+1)+laneW/2;if(o.type==='rock'){ctx.font=`${Math.floor(w*.075)}px Arial`;ctx.fillText('🪨',x-w*.035,o.y)}else{ctx.fillStyle='#8c7653';ctx.fillRect(x-laneW/2+5,o.y-10,laneW-10,20)}if(o.y>h*.78&&o.y<h*.91&&o.lane===race.lane){race.speed=Math.max(0,race.speed-2.2*dt)}}
for(const r of race.rivals){r.y+=race.speed*.62*dt;if(r.y>h+50){r.y=-100-Math.random()*260;r.lane=Math.floor(Math.random()*3)-1}let x=roadX+laneW*(r.lane+1)+laneW/2;ctx.font=`${Math.floor(w*.09)}px Arial`;ctx.fillText('🏍️',x-w*.045,r.y)}
let px=roadX+laneW*(race.lane+1)+laneW/2;ctx.font=`${Math.floor(w*.105)}px Arial`;ctx.fillText('🏍️',px-w*.052,h*.88);
ctx.fillStyle='#fff';ctx.font=`bold ${Math.floor(w*.04)}px Arial`;ctx.fillText('FINISH: 500 m',w*.39,Math.max(25,h*.05));
document.getElementById('speed').textContent=Math.round(race.speed)+' km/h';document.getElementById('distance').textContent=Math.floor(race.distance)+' / 500 m';if(race.distance>=500){finishRace(true);return}race.raf=requestAnimationFrame(drawRace)}
function holdButton(id,down,up){const el=document.getElementById(id);el.addEventListener('pointerdown',e=>{e.preventDefault();down()});['pointerup','pointerleave','pointercancel'].forEach(ev=>el.addEventListener(ev,e=>{e.preventDefault();up()}))}
holdButton('leftBtn',()=>race.lane=Math.max(-1,race.lane-1),()=>{});holdButton('rightBtn',()=>race.lane=Math.min(1,race.lane+1),()=>{});holdButton('gasBtn',()=>race.gas=true,()=>race.gas=false);holdButton('brakeBtn',()=>race.braking=true,()=>race.braking=false);
setInterval(()=>{if(race.running){if(race.gas)race.speed=Math.min(180,race.speed+2.4);else if(race.braking)race.speed=Math.max(0,race.speed-4);else race.speed=Math.max(20,race.speed-.35)}},60);
window.addEventListener('resize',()=>{if(race.running)resizeRaceCanvas()});

// Original endless runner: swipe-only controls, endless procedural track, local missions/unlocks.
let runner={active:false,raf:0,last:0,lane:0,playerY:0,jump:0,slide:0,speed:5,score:0,coins:0,objects:[],spawn:0,over:false};
const runnerStoreKey='ga_runner_v1';
function runnerData(){try{return JSON.parse(localStorage.getItem(runnerStoreKey))||{coins:0,best:0,runs:0,characters:['Rookie'],character:'Rookie',boost:0,claimed:[]}}catch(e){return {coins:0,best:0,runs:0,characters:['Rookie'],character:'Rookie',boost:0,claimed:[]}}}
function saveRunner(d){localStorage.setItem(runnerStoreKey,JSON.stringify(d))}
function runnerOpen(){document.querySelectorAll('.page').forEach(p=>p.classList.remove('active'));document.getElementById('runnerPage').classList.remove('hidden');runnerMenuRefresh();runnerShow('menu')}
function runnerExit(){runnerStop();document.getElementById('runnerPage').classList.add('hidden');go('arena')}
function runnerShow(which){runnerStop();const menu=document.getElementById('runnerMenu'),sub=document.getElementById('runnerSub'),play=document.getElementById('runnerPlay'),result=document.getElementById('runnerResult');[menu,sub,play,result].forEach(x=>x.classList.add('hidden'));if(which==='menu'){menu.classList.remove('hidden');runnerMenuRefresh();return}sub.classList.remove('hidden');let d=runnerData(),html='';
 if(which==='missions'){html='<h3>🎯 Missions</h3><p>Run 500 metres · Reward: 30 coins</p><p>Collect 25 coins in one run · Reward: 20 coins</p><p>Complete 3 runs · Reward: 25 coins</p><button class="primary" onclick="runnerShow(\'menu\')">BACK</button>'}
 if(which==='characters'){html='<h3>🧍 Characters</h3><p>Rookie — unlocked</p><p>Street Star — 150 coins</p><p>Neon Runner — 300 coins</p><button class="primary" onclick="runnerBuyCharacter(\'Street Star\',150)">UNLOCK STREET STAR</button><button class="primary" onclick="runnerBuyCharacter(\'Neon Runner\',300)">UNLOCK NEON RUNNER</button><button class="secondary" onclick="runnerShow(\'menu\')">BACK</button>'}
 if(which==='upgrades'){html='<h3>⚡ Upgrades</h3><p>Coin magnet upgrade · 100 coins</p><p>Score multiplier upgrade · 200 coins</p><button class="primary" onclick="runnerBuyUpgrade(100,\'magnet\')">BUY COIN MAGNET</button><button class="primary" onclick="runnerBuyUpgrade(200,\'multiplier\')">BUY SCORE BOOST</button><button class="secondary" onclick="runnerShow(\'menu\')">BACK</button>'}
 if(which==='rewards'){html=`<h3>🎁 Rewards</h3><p>Wallet coins: <b>${d.coins}</b></p><p>Best run: <b>${d.best}</b></p><p>Runs completed: <b>${d.runs}</b></p><p class="runner-small">Rewards are in-game coins and unlocks; they are not cash or Telegram Stars.</p><button class="secondary" onclick="runnerShow('menu')">BACK</button>`}
 sub.innerHTML=html;}
function runnerMenuRefresh(){let d=runnerData();document.getElementById('menuCoins').textContent=d.coins;document.getElementById('menuBest').textContent=d.best}
function runnerBuyCharacter(name,cost){let d=runnerData();if(d.characters.includes(name)){d.character=name;saveRunner(d);toast(name+' selected');return}if(d.coins<cost){toast('Not enough coins yet');return}d.coins-=cost;d.characters.push(name);d.character=name;saveRunner(d);runnerShow('characters');toast(name+' unlocked!')}
function runnerBuyUpgrade(cost,key){let d=runnerData();if(d[key]){toast('Already upgraded');return}if(d.coins<cost){toast('Not enough coins yet');return}d.coins-=cost;d[key]=true;saveRunner(d);runnerShow('upgrades');toast('Upgrade purchased!')}
function runnerStart(){const d=runnerData();runner={active:true,raf:0,last:0,lane:0,jump:0,slide:0,speed:5,score:0,coins:0,objects:[],spawn:0,over:false};document.getElementById('runnerMenu').classList.add('hidden');document.getElementById('runnerSub').classList.add('hidden');document.getElementById('runnerResult').classList.add('hidden');document.getElementById('runnerPlay').classList.remove('hidden');runnerDraw();runner.raf=requestAnimationFrame(runnerLoop)}
function runnerStop(){runner.active=false;if(runner.raf)cancelAnimationFrame(runner.raf);runner.raf=0}
function runnerSwipe(dx,dy){if(!runner.active)return;if(Math.abs(dx)>Math.abs(dy)){runner.lane=Math.max(-1,Math.min(1,runner.lane+(dx>0?1:-1)))}else if(dy<0){runner.jump=24;runner.slide=0}else{runner.slide=22;runner.jump=0}}
let runnerTouch=null;const rc=document.getElementById('runnerCanvas');rc.addEventListener('pointerdown',e=>{runnerTouch={x:e.clientX,y:e.clientY};rc.setPointerCapture?.(e.pointerId)});rc.addEventListener('pointerup',e=>{if(!runnerTouch)return;runnerSwipe(e.clientX-runnerTouch.x,e.clientY-runnerTouch.y);runnerTouch=null});
function runnerLoop(ts){if(!runner.active)return;let dt=Math.min(2,(ts-runner.last||16)/16);runner.last=ts;runner.score+=runner.speed*.12*dt;runner.speed=Math.min(13,5+runner.score/500);runner.spawn-=dt;if(runner.spawn<=0){let lane=Math.floor(Math.random()*3)-1;let type=Math.random()<.24?'coin':(Math.random()<.55?'barrier':'train');runner.objects.push({lane,y:-50,type,hit:false});runner.spawn=Math.max(20,48-runner.speed*2)}if(runner.jump>0)runner.jump-=dt;if(runner.slide>0)runner.slide-=dt;for(const o of runner.objects){o.y+=runner.speed*dt*5;if(!o.hit&&o.y>530&&o.y<630&&o.lane===runner.lane){if(o.type==='coin'){o.hit=true;runner.coins++}else if(runner.jump<=0&&runner.slide<=0){runnerFinish();return}else{o.hit=true}}}runner.objects=runner.objects.filter(o=>o.y<760&&!o.hit);runnerDraw();document.getElementById('runScore').textContent=Math.floor(runner.score);document.getElementById('runCoins').textContent=runner.coins;document.getElementById('runBest').textContent=runnerData().best;runner.raf=requestAnimationFrame(runnerLoop)}
function runnerDraw(){let c=rc.getContext('2d'),w=rc.width,h=rc.height;c.clearRect(0,0,w,h);let sky=c.createLinearGradient(0,0,0,h);sky.addColorStop(0,'#76b9d2');sky.addColorStop(.42,'#d4e6d2');sky.addColorStop(.43,'#3e7657');sky.addColorStop(1,'#183e35');c.fillStyle=sky;c.fillRect(0,0,w,h);c.fillStyle='#343b45';c.beginPath();c.moveTo(w*.25,0);c.lineTo(w*.75,0);c.lineTo(w*.98,h);c.lineTo(w*.02,h);c.closePath();c.fill();c.strokeStyle='#d6d7c8';c.lineWidth=5;c.beginPath();c.moveTo(w*.5,0);c.lineTo(w*.5,h);c.stroke();for(let y=80;y<h;y+=100){c.strokeStyle='#ffffff45';c.lineWidth=3;c.beginPath();c.moveTo(w*.25,y);c.lineTo(w*.75,y);c.stroke()}for(const o of runner.objects){let x=w*(.5+o.lane*.19),sz=20+o.y*.045;if(o.type==='coin'){c.fillStyle='#ffd84a';c.beginPath();c.arc(x,o.y,sz*.45,0,Math.PI*2);c.fill()}else{c.fillStyle=o.type==='train'?'#d24e48':'#e9a13a';c.fillRect(x-sz*.65,o.y-sz,sz*1.3,sz*1.5);c.fillStyle='#fff7';c.fillRect(x-sz*.35,o.y-sz*.7,sz*.7,sz*.35)}}let x=w*(.5+runner.lane*.19),base=h*.82-(runner.jump>0?Math.sin((24-runner.jump)/24*Math.PI)*100:0);c.font='58px Arial';c.textAlign='center';c.fillText('🏃',x,base);if(runner.slide>0){c.fillStyle='#ffffff55';c.fillRect(x-35,base-15,70,18)}}
function runnerFinish(){runnerStop();let d=runnerData(),score=Math.floor(runner.score);d.coins+=runner.coins;d.best=Math.max(d.best,score);d.runs++;saveRunner(d);document.getElementById('runnerPlay').classList.add('hidden');let r=document.getElementById('runnerResult');r.classList.remove('hidden');r.innerHTML=`<h2>Run Over!</h2><div class="runner-card"><h1>${score}</h1><p>Score</p><b>🪙 ${runner.coins} coins collected</b><p>Best score: ${d.best}</p></div><button class="primary" onclick="runnerStart()">▶ RUN AGAIN</button><button class="secondary" onclick="runnerShow('rewards')">🎁 CLAIM REWARDS</button><button class="secondary" onclick="runnerShow('menu')">MAIN MENU</button>`;runnerMenuRefresh()}

renderGames();loadProfile();setInterval(poll,1800);
</script>
</body></html>"""


def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          tg_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT,
          special_id TEXT UNIQUE, points INTEGER DEFAULT 0,
          wins INTEGER DEFAULT 0, losses INTEGER DEFAULT 0,
          invited_by INTEGER, invite_awarded INTEGER DEFAULT 0,
          last_seen REAL DEFAULT 0, created REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS invitations(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          from_id INTEGER NOT NULL, to_id INTEGER NOT NULL,
          game TEXT NOT NULL, status TEXT DEFAULT 'pending',
          created REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS results(
          id INTEGER PRIMARY KEY AUTOINCREMENT, tg_id INTEGER NOT NULL,
          game TEXT NOT NULL, outcome TEXT NOT NULL,
          opponent TEXT, created REAL NOT NULL
        );
        """)
        c.commit()


def get_user(tg_id):
    with db() as c:
        return c.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,)).fetchone()


def ensure_user(tg_user, start_arg=None):
    with db() as c:
        row = c.execute("SELECT * FROM users WHERE tg_id=?", (tg_user.id,)).fetchone()
        if row:
            c.execute("UPDATE users SET username=?,first_name=? WHERE tg_id=?",
                      (tg_user.username or "", tg_user.first_name or "", tg_user.id))
            c.commit()
            return
        special = "GA-" + secrets.token_hex(3).upper()
        while c.execute("SELECT 1 FROM users WHERE special_id=?", (special,)).fetchone():
            special = "GA-" + secrets.token_hex(3).upper()
        inviter = None
        if start_arg and start_arg.startswith("ref_"):
            try:
                inviter = int(start_arg[4:])
                if inviter == tg_user.id or not c.execute(
                    "SELECT 1 FROM users WHERE tg_id=?", (inviter,)
                ).fetchone():
                    inviter = None
            except ValueError:
                inviter = None
        c.execute("""INSERT INTO users(tg_id,username,first_name,special_id,invited_by,created)
                     VALUES(?,?,?,?,?,?)""",
                  (tg_user.id, tg_user.username or "", tg_user.first_name or "",
                   special, inviter, time.time()))
        if inviter:
            c.execute("UPDATE users SET points=points+?,invite_awarded=invite_awarded+1 WHERE tg_id=?",
                      (INVITE_POINTS, inviter))
        c.commit()


def verify_init_data(init_data):
    if not init_data or BOT_TOKEN == "PASTE_BOT_TOKEN_HERE":
        return None
    try:
        parsed = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True))
        received_hash = parsed.pop("hash", None)
        if not received_hash:
            return None
        data_check = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
        secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calculated = hmac.new(secret_key, data_check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calculated, received_hash):
            return None
        auth_date = int(parsed.get("auth_date", "0"))
        if abs(time.time() - auth_date) > 86400:
            return None
        user_data = json.loads(parsed["user"])
        return int(user_data["id"])
    except Exception:
        return None


def authorized(request):
    uid = verify_init_data(request.headers.get("X-Telegram-Init-Data", ""))
    if not uid or not get_user(uid):
        raise web.HTTPUnauthorized(text=json.dumps({"error": "Open this Mini App from the Gamers Arena bot."}),
                                    content_type="application/json")
    with db() as c:
        c.execute("UPDATE users SET last_seen=? WHERE tg_id=?", (time.time(), uid))
        c.commit()
    return uid


def json_response(data, status=200):
    return web.Response(text=json.dumps(data), status=status, content_type="application/json")


async def index(request):
    return web.Response(text=HTML, content_type="text/html")


async def api_profile(request):
    uid = authorized(request)
    with db() as c:
        u = c.execute("SELECT * FROM users WHERE tg_id=?", (uid,)).fetchone()
    bot_name = BOT_USERNAME
    return json_response({
        "special_id": u["special_id"], "points": u["points"],
        "wins": u["wins"], "losses": u["losses"],
        "invite_link": f"https://t.me/{bot_name}?start=ref_{uid}"
    })


async def api_lookup(request):
    uid = authorized(request)
    data = await request.json()
    special = str(data.get("special_id", "")).strip().upper()
    with db() as c:
        target = c.execute("SELECT tg_id,special_id FROM users WHERE special_id=?",
                           (special,)).fetchone()
    if not target or target["tg_id"] == uid:
        return json_response({"error": "Player not found or this is your own ID."}, 404)
    return json_response({"special_id": target["special_id"]})


async def api_invite(request):
    uid = authorized(request)
    data = await request.json()
    special = str(data.get("target_id", "")).strip().upper()
    game = str(data.get("game", ""))[:40]
    if game not in ("Tic-Tac-Toe", "Bike Race", "Endless Run", "Riddles", "General Knowledge", "Rock Paper Scissors", "Guess the Number", "Word Puzzle", "Dice Game", "Math Challenge", "Memory Challenge", "Mystery Challenge", "Emoji Guessing", "Guess the Word", "Connect Four", "Scrabble", "Fruit Slice"):
        return json_response({"error": "That game is not available for invitations yet."}, 400)
    with db() as c:
        target = c.execute("SELECT tg_id,special_id,last_seen FROM users WHERE special_id=?",
                           (special,)).fetchone()
        if not target or target["tg_id"] == uid:
            return json_response({"error": "Player not found."}, 404)
        cur = c.execute("INSERT INTO invitations(from_id,to_id,game,created) VALUES(?,?,?,?)",
                        (uid, target["tg_id"], game, time.time()))
        invite_id = cur.lastrowid
        sender = c.execute("SELECT special_id FROM users WHERE tg_id=?", (uid,)).fetchone()
        c.commit()
    # If Mini App has not pinged recently, send a Telegram notification.
    if time.time() - target["last_seen"] > INVITE_OPEN_SECONDS:
        app = request.app["telegram_app"]
        try:
            bot_username = BOT_USERNAME
            keyboard = InlineKeyboardMarkup([[
                InlineKeyboardButton("OPEN INVITATION", url=f"https://t.me/{bot_username}?start=invite_{invite_id}")
            ]])
            await app.bot.send_message(
                chat_id=target["tg_id"],
                text=f"🎮 {sender['special_id']} invited you to play {game}!\nOpen Gamers Arena to respond.",
                reply_markup=keyboard
            )
        except Exception:
            log.exception("Could not send invite notification")
    return json_response({"ok": True, "invite_id": invite_id})


async def api_state(request):
    uid = authorized(request)
    with db() as c:
        inv = c.execute("""SELECT i.id,i.game,u.special_id AS from_id
                           FROM invitations i JOIN users u ON u.tg_id=i.from_id
                           WHERE i.to_id=? AND i.status='pending'
                           ORDER BY i.id DESC LIMIT 1""", (uid,)).fetchone()
    return json_response({"invitation": dict(inv) if inv else None})


async def api_invite_respond(request):
    uid = authorized(request)
    data = await request.json()
    invite_id = int(data.get("invite_id", 0))
    answer = data.get("answer")
    if answer not in ("accept", "deny"):
        return json_response({"error": "Invalid response."}, 400)
    with db() as c:
        inv = c.execute("SELECT * FROM invitations WHERE id=? AND to_id=? AND status='pending'",
                        (invite_id, uid)).fetchone()
        if not inv:
            return json_response({"error": "Invitation is no longer available."}, 404)
        c.execute("UPDATE invitations SET status=? WHERE id=?",
                  ("accepted" if answer == "accept" else "denied", invite_id))
        c.commit()
    if answer == "accept":
        with db() as c:
            other = c.execute("SELECT special_id FROM users WHERE tg_id=?",
                              (inv["from_id"],)).fetchone()
        try:
            await request.app["telegram_app"].bot.send_message(
                chat_id=inv["from_id"],
                text=f"✅ {other['special_id']} accepted your {inv['game']} invitation."
            )
        except Exception:
            pass
    return json_response({"ok": True, "game": inv["game"]})


async def api_result(request):
    uid = authorized(request)
    data = await request.json()
    game = str(data.get("game", ""))[:40]
    outcome = data.get("outcome")
    opponent = str(data.get("opponent", "Solo"))[:80]
    if game not in ("Tic-Tac-Toe", "Bike Race", "Riddles", "General Knowledge", "Rock Paper Scissors", "Guess the Number", "Word Puzzle", "Dice Game", "Math Challenge", "Memory Challenge", "Mystery Challenge", "Emoji Guessing", "Endless Run", "Guess the Word", "Connect Four", "Scrabble", "Fruit Slice") or outcome not in ("win", "loss", "draw"):
        return json_response({"error": "Invalid result."}, 400)
    with db() as c:
        # Result request is accepted once per short game result nonce from client session.
        # The result is logged; game outcomes are currently solo client-side in this starter.
        if outcome == "win":
            c.execute("UPDATE users SET points=points+?,wins=wins+1 WHERE tg_id=?",
                      (POINTS_PER_WIN, uid))
        elif outcome == "loss":
            c.execute("UPDATE users SET losses=losses+1 WHERE tg_id=?", (uid,))
        c.execute("INSERT INTO results(tg_id,game,outcome,opponent,created) VALUES(?,?,?,?,?)",
                  (uid, game, outcome, opponent, time.time()))
        user = c.execute("SELECT special_id FROM users WHERE tg_id=?", (uid,)).fetchone()
        c.commit()
    # Announce each result in the Support group with an inline Mini App button.
    try:
        solo = opponent.strip().lower() in ("solo", "computer", "race", "")
        play_keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("🎮 INLINE PLAY GAME", web_app=WebAppInfo(url=WEBAPP_URL))
        ]])
        if outcome == "win" and solo:
            message = (f"🏆 User {user['special_id']}\n\n"
                       f"Just won a solo game of {game}!\n\n"
                       "What are you waiting for?\n"
                       "Challenge him!")
        elif outcome == "win":
            message = (f"🏆 User {user['special_id']}\n\n"
                       f"Just won against {opponent}!\n\n"
                       "What are you waiting for?\n"
                       "Play game!")
        elif outcome == "loss" and solo:
            message = (f"😱 User {user['special_id']}\n\n"
                       f"Lost a solo game of {game}.\n\n"
                       "OMG WOW!\n\n"
                       "Then go beat it!")
        elif outcome == "loss":
            message = (f"😱 User {user['special_id']}\n\n"
                       f"Lost a game against {opponent}.\n\n"
                       "OMG WOW!\n\n"
                       "Then go beat him!")
        else:
            message = (f"🤝 User {user['special_id']} drew a game of {game}.")
        await request.app["telegram_app"].bot.send_message(
            chat_id=SUPPORT_CHAT_ID, text=message, reply_markup=play_keyboard
        )
    except Exception:
        log.exception("Could not post result to support group")
    return json_response({"ok": True})


async def api_leaderboard(request):
    authorized(request)
    with db() as c:
        rows = c.execute("""SELECT special_id,points,wins,losses FROM users
                            ORDER BY wins DESC, points DESC, losses ASC LIMIT 100""").fetchall()
    return json_response({"players": [dict(r) for r in rows]})


async def api_invites(request):
    uid = authorized(request)
    with db() as c:
        row = c.execute("SELECT invite_awarded FROM users WHERE tg_id=?", (uid,)).fetchone()
    return json_response({"count": row["invite_awarded"]})


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    start_arg = context.args[0] if context.args else None
    ensure_user(user, start_arg)
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🎮 PLAY GAME", web_app=WebAppInfo(url=WEBAPP_URL))],
        [InlineKeyboardButton("🛠️ DEV CHANNEL", url=DEV_CHANNEL_URL),
         InlineKeyboardButton("📢 OFFICIAL CHANNEL", url=OFFICIAL_CHANNEL_URL)],
        [InlineKeyboardButton("🎧 CONTACT SUPPORT", url=SUPPORT_URL)]
    ])
    text = (
        f"Welcome to Gamers Arena, {user.first_name}! 🎮\n\n"
        "Play exciting games, challenge friends, earn game points and climb the leaderboard.\n\n"
        "Tap PLAY GAME to open the Mini App."
    )
    if start_arg and start_arg.startswith("invite_"):
        try:
            invite_id = int(start_arg.split("_", 1)[1])
            with db() as c:
                inv = c.execute("""SELECT i.game,u.special_id FROM invitations i
                                   JOIN users u ON u.tg_id=i.from_id
                                   WHERE i.id=? AND i.to_id=? AND i.status='pending'""",
                                (invite_id, user.id)).fetchone()
            if inv:
                text += f"\n\n📩 Pending invitation: {inv['special_id']} invited you to play {inv['game']}."
        except Exception:
            pass
    await update.message.reply_text(text, reply_markup=keyboard)


async def post_init(application):
    init_db()
    app = web.Application()
    app["telegram_app"] = application
    app.router.add_get("/", index)
    app.router.add_get("/api/profile", api_profile)
    app.router.add_post("/api/lookup", api_lookup)
    app.router.add_post("/api/invite", api_invite)
    app.router.add_get("/api/state", api_state)
    app.router.add_post("/api/invitation/respond", api_invite_respond)
    app.router.add_post("/api/result", api_result)
    app.router.add_get("/api/leaderboard", api_leaderboard)
    app.router.add_get("/api/invites", api_invites)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    application.bot_data["web_runner"] = runner
    log.info("Gamers Arena web server listening on port %s", PORT)


async def post_shutdown(application):
    runner = application.bot_data.get("web_runner")
    if runner:
        await runner.cleanup()


def main():
    if BOT_TOKEN == "PASTE_BOT_TOKEN_HERE":
        raise SystemExit("Set BOT_TOKEN environment variable before running.")
    if "YOUR-HTTPS-HOST" in WEBAPP_URL or not WEBAPP_URL.startswith("https://"):
        raise SystemExit("Set WEBAPP_URL to your publicly hosted HTTPS Mini App URL.")
    init_db()
    application = Application.builder().token(BOT_TOKEN).post_init(post_init).post_shutdown(post_shutdown).build()
    application.add_handler(CommandHandler("start", start))
    log.info("Gamers Arena bot is starting...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
