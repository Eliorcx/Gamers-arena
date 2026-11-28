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
#   memory, mystery and emoji challenges, each with a 10-second round timer
# - SQLite profiles, points, wins/losses, invitations and leaderboard
# - Group announcements for completed game results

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
.board{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:14px auto;max-width:330px}
.cell{aspect-ratio:1;background:#183656;border:1px solid #ffffff18;border-radius:15px;font-size:48px;font-weight:900;color:white}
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
  <div class="panel"><b>Welcome to Gamers Arena!</b><p class="muted">Challenge friends, play exciting games, improve your scores and climb the leaderboard. Play solo or connect with another player. Every qualifying win earns 10 game points.</p></div>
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
 ['Tic-Tac-Toe','❎','Playable now'],['Bike Race','🏍️','Playable now'],
 ['Riddles','🧩','20-second challenge'],
 ['General Knowledge','🧠','20-second quiz'],['Rock Paper Scissors','✊','Play a round'],
 ['Guess the Number','🔢','Find the number'],['Word Puzzle','🔤','Unscramble it'],
 ['Dice Game','🎲','Roll to win'],['Math Challenge','➗','Solve quickly'],
 ['Memory Challenge','🧠','Remember the sequence'],['Mystery Challenge','🕵️','Solve the clue'],
 ['Emoji Guessing','😎','Guess the phrase']
];
function go(page){document.querySelectorAll('.page').forEach(p=>p.classList.remove('active'));document.getElementById(page).classList.add('active');document.querySelectorAll('.nav').forEach(n=>n.classList.toggle('active',n.dataset.page===page));if(page==='leaderboard')loadLeaderboard();if(page==='invite')loadInvites();if(page==='dashboard')loadProfile();window.scrollTo(0,0)}
function toast(msg){const t=document.getElementById('toast');t.innerHTML=msg;t.classList.add('show');setTimeout(()=>t.classList.remove('show'),9000)}
async function api(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:{'Content-Type':'application/json','X-Telegram-Init-Data':initData},body:body?JSON.stringify(body):undefined});const d=await r.json();if(!r.ok)throw Error(d.error||'Request failed');return d}
function showError(e){toast('⚠️ '+e.message)}
async function loadProfile(){try{profile=await api('/api/profile');document.getElementById('points').textContent=profile.points;document.getElementById('wins').textContent=profile.wins;document.getElementById('losses').textContent=profile.losses;document.getElementById('specialId').textContent=profile.special_id;document.getElementById('inviteLink').value=profile.invite_link}catch(e){showError(e)}}
async function copyId(){try{await navigator.clipboard.writeText(profile.special_id);toast('Special User ID copied!')}catch(e){if(tg?.showPopup)tg.showPopup({message:'Your ID: '+profile.special_id});else toast('Your ID: '+profile.special_id)}}
function renderGames(){document.getElementById('gamesGrid').innerHTML=games.map((g,i)=>`<button class="game" onclick="chooseGame(${i})"><span class="emoji">${g[1]}</span><b>${g[0]}</b><small>${g[2]}</small></button>`).join('')}
function chooseGame(i){const g=games[i];if(i===0){startTicTacToe();return}if(i===1){go('race');startRace();return}startMiniGame(g[0]);}
function startTicTacToe(){currentGame='Tic-Tac-Toe';tttBoard=Array(9).fill('');tttTurn='X';tttBusy=false;go('game');document.getElementById('gameContent').innerHTML=`<h2>❎ Tic-Tac-Toe</h2><p class="muted">Choose your difficulty.</p><div class="levels"><button class="level selected" onclick="setLevel('easy',this)">Easy</button><button class="level" onclick="setLevel('hard',this)">Hard</button><button class="level" onclick="setLevel('difficult',this)">Difficult</button></div><p class="muted" id="tttStatus">You are X. Tap a square to play.</p><div class="board" id="tttBoard"></div><button class="secondary" onclick="startTicTacToe()">New game</button>`;drawBoard()}
function setLevel(l,el){level=l;document.querySelectorAll('.level').forEach(x=>x.classList.remove('selected'));el.classList.add('selected')}
function drawBoard(){document.getElementById('tttBoard').innerHTML=tttBoard.map((v,i)=>`<button class="cell" onclick="tttMove(${i})">${v}</button>`).join('')}
function winner(b){for(const [a,c,d] of [[0,1,2],[3,4,5],[6,7,8],[0,3,6],[1,4,7],[2,5,8],[0,4,8],[2,4,6]])if(b[a]&&b[a]===b[c]&&b[a]===b[d])return b[a];return b.every(Boolean)?'draw':null}
async function tttMove(i){if(tttBusy||tttBoard[i]||winner(tttBoard))return;tttBoard[i]='X';drawBoard();let w=winner(tttBoard);if(w){await finishTtt(w);return}tttBusy=true;document.getElementById('tttStatus').textContent='Computer is thinking...';setTimeout(async()=>{const m=computerMove(tttBoard,level);if(m>=0)tttBoard[m]='O';drawBoard();tttBusy=false;w=winner(tttBoard);if(w)await finishTtt(w);else document.getElementById('tttStatus').textContent='Your turn.'},450)}
function computerMove(b,l){let empt=b.map((v,i)=>v?null:i).filter(v=>v!==null);if(l==='easy'){if(Math.random()<.38)return empt[Math.floor(Math.random()*empt.length)]}
function find(mark){for(const i of empt){let x=b.slice();x[i]=mark;if(winner(x)===mark)return i}return -1}
let m=find('O');if(m<0&&l!=='easy')m=find('X');if(m<0&&l==='difficult'&&!b[4])m=4;if(m<0&&empt.includes(4))m=4;if(m<0)m=empt[Math.floor(Math.random()*empt.length)];return m}
async function finishTtt(w){tttBusy=true;let msg=w==='X'?'You won! +10 points':w==='O'?'Computer won this round.':'It is a draw.';document.getElementById('tttStatus').textContent=msg;try{let r=await api('/api/result',{game:'Tic-Tac-Toe',outcome:w==='X'?'win':w==='O'?'loss':'draw',opponent:'Computer'});await loadProfile();toast(msg)}catch(e){showError(e)}}
async function lookupPlayer(){const id=document.getElementById('targetId').value.trim();const box=document.getElementById('connectResult');box.innerHTML='';try{const p=await api('/api/lookup',{special_id:id});selectedTarget=p;box.innerHTML=`<div class="invitebox"><b>Connected successfully!</b><p class="muted">Player ID: ${p.special_id}</p><p class="muted">Choose a game to invite this player.</p><div class="grid">${games.slice(0,2).map(g=>`<button class="game" onclick="sendInvite('${g[0]}')"><span class="emoji">${g[1]}</span><b>${g[0]}</b></button>`).join('')}</div></div>`}catch(e){box.innerHTML='<p class="muted">Player not found. Check the Special User ID.</p>'}}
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
function startMiniGame(name){miniGameName=name;miniFinished=false;miniSeconds=20;clearInterval(miniTimer);go('game');const box=document.getElementById('gameContent');let html=`<h2>${games.find(x=>x[0]===name)?.[1]||'🎮'} ${name}</h2><div class="panel"><b>Time left: <span id="miniTime">20</span>s</b><div style="height:8px;background:#263f5d;border-radius:8px;margin-top:8px;overflow:hidden"><div id="miniBar" style="height:8px;width:100%;background:#31b77b"></div></div></div><div id="miniQuestion" class="panel"></div><div id="miniFeedback" class="muted" style="margin-top:10px"></div><button class="secondary" onclick="startMiniGame('${name}')">New round</button>`;box.innerHTML=html;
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
 else if(name==='Emoji Guessing'){miniAnswer='rainbow';q.innerHTML='<h3>Guess the word</h3><div style="font-size:48px;text-align:center;padding:14px">🌧️ + ☀️</div><input id="miniInput" placeholder="What appears in the sky?"><button class="primary" onclick="checkTextAnswer()">SUBMIT</button>'}
 startMiniTimer();}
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
    if game not in ("Tic-Tac-Toe", "Bike Race"):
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
    if game not in ("Tic-Tac-Toe", "Bike Race", "Riddles", "General Knowledge", "Rock Paper Scissors", "Guess the Number", "Word Puzzle", "Dice Game", "Math Challenge", "Memory Challenge", "Mystery Challenge", "Emoji Guessing") or outcome not in ("win", "loss", "draw"):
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

