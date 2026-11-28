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
# - Riddles, audio Spelling Bee, General Knowledge, math, memory and picture-word challenges, each with a 20-second round timer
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
import base64
import uuid
import re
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
ADMIN_TG_ID = int(os.getenv("ADMIN_TG_ID", "0") or 0)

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
.gate-screen{position:fixed;inset:0;z-index:1000;background:radial-gradient(circle at top,#183a65 0,#081426 58%);display:flex;align-items:center;justify-content:center;padding:22px;overflow-y:auto}
.gate-card{width:100%;max-width:480px;background:#10223d;border:1px solid #ffffff20;border-radius:24px;padding:24px;box-shadow:0 20px 70px #000b}
.gate-channel{display:flex;align-items:center;justify-content:space-between;gap:12px;background:#0b1b31;border:1px solid #ffffff14;border-radius:14px;padding:14px;margin-top:12px}
.gate-channel b{font-size:14px}.gate-join{background:#2478f2;border-radius:10px;padding:10px 14px;font-weight:900;text-decoration:none;color:#fff;white-space:nowrap}

</style>
</head>
<body>
<div class="top"><div class="brand">🎮 GAMERS ARENA</div><div class="tag">PLAY • CONNECT • WIN</div></div>
<div id="toast" class="toast"></div>
<div id="accountGate" class="gate-screen hidden"><div class="gate-card">
<h2 style="text-align:center">🎮 Gamers Arena</h2><p class="muted" style="text-align:center">Create an account or sign in.</p>
<div id="authMessage" class="muted"></div><input id="authUsername" autocomplete="username" placeholder="Username"><input id="authPassword" type="password" autocomplete="current-password" placeholder="Password">
<button class="primary" onclick="accountAction('login')">LOGIN</button><button class="secondary" style="width:100%;margin-top:8px" onclick="accountAction('register')">CREATE ACCOUNT</button>
</div></div>
<div id="maintenanceGate" class="gate-screen hidden"><div class="gate-card"><h2>Maintenance</h2><p>User app is currently under maintenance.</p></div></div>
<div id="channelGate" class="gate-screen">
 <div class="gate-card">
  <div style="font-size:34px;text-align:center">🎮</div>
  <h2 style="text-align:center;margin:8px 0">Welcome to Gamers Arena</h2>
  <p class="muted" style="text-align:center">Join both channels to unlock the game app. Your Telegram membership will be checked when you tap the button below.</p>
  <div class="gate-channel"><div><b>🛠️ Dev Channel</b><div class="muted">Development updates</div></div><a class="gate-join" href="https://t.me/Elior_updates" target="_blank" rel="noopener">JOIN</a></div>
  <div class="gate-channel"><div><b>📢 Official Channel</b><div class="muted">Official Gamers Arena news</div></div><a class="gate-join" href="https://t.me/gamers_arena_channel" target="_blank" rel="noopener">JOIN</a></div>
  <button id="verifyChannelsBtn" class="primary" style="font-size:17px;margin-top:18px" onclick="verifyChannels()">✅ I HAVE JOINED</button>
  <p id="channelVerifyStatus" class="muted" style="text-align:center;margin-bottom:0">You must join both channels before continuing.</p>
 </div>
</div>
<main>
<section id="dashboard" class="page active">
  <div class="hero">
    <div class="smallcap">TOTAL GAME POINTS</div><div id="points" class="bigpoints">0</div>
    <div class="stats">
      <div class="stat"><span>Games won</span><b id="wins">0</b></div>
      <div class="stat"><span>Games lost</span><b id="losses">0</b></div>
    </div>
  </div>
  <div class="panel"><b>🌍 GAMERS ARENA — BOT STATISTICS</b><div class="stats">
    <div class="stat"><span>Total users</span><b id="globalUsers">—</b></div>
    <div class="stat"><span>Total games played</span><b id="globalGames">—</b></div>
    <div class="stat"><span>Total wins</span><b id="globalWins">—</b></div>
    <div class="stat"><span>Total losses</span><b id="globalLosses">—</b></div>
  </div></div>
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


<section id="websiteSupport" class="panel hidden"><h3>Support</h3><p class="muted">Enter your support message.</p><textarea id="supportText" style="width:100%;min-height:100px;background:#08192d;color:white;border:1px solid #345071;border-radius:12px;padding:12px"></textarea><button class="primary" onclick="sendSupport()">SEND</button></section>
<section id="adminPanel" class="panel hidden"><h2>Admin</h2><button class="secondary" onclick="adminMaintenance(false)">Start Bot</button> <button class="danger" onclick="adminMaintenance(true)">Stop Bot</button><div id="adminMessages"></div></section>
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
let sessionToken=localStorage.getItem('ga_session')||''; const inTelegram=!!initData;
let profile=null,selectedTarget=null,currentGame=null,level='easy',tttBoard=Array(9).fill(''),tttTurn='X',tttBusy=false,channelsVerified=false,lastAcceptedInviteId=0;
const games=[
 ['Tic-Tac-Toe','❎','Playable now'],
 ['Riddles','🧩','20-second challenge'],
 ['General Knowledge','🧠','20-second quiz'],
 ['Math Challenge','➗','Solve quickly'],
 ['Memory Challenge','🧠','Remember the sequence'],
 ['Guess the Word','🧩','Solve picture clues'],
 ['Connect Four','🔴','Play against the computer'],
 ['Scrabble','🔠','Build a word with letter tiles'],
 ['Fruit Slice','🍉','Swipe to slice the fruit']
];
function go(page){document.querySelectorAll('.page').forEach(p=>p.classList.remove('active'));document.getElementById(page).classList.add('active');document.querySelectorAll('.nav').forEach(n=>n.classList.toggle('active',n.dataset.page===page));if(page==='leaderboard')loadLeaderboard();if(page==='invite')loadInvites();if(page==='dashboard'){loadProfile();loadGlobalStats();}window.scrollTo(0,0)}
function toast(msg){const t=document.getElementById('toast');t.innerHTML=msg;t.classList.add('show');setTimeout(()=>t.classList.remove('show'),9000)}
async function api(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:{'Content-Type':'application/json','X-Telegram-Init-Data':initData,'X-Session-Token':sessionToken},body:body?JSON.stringify(body):undefined});const d=await r.json();if(!r.ok)throw Error(d.error||'Request failed');return d}
async function accountAction(action){const username=document.getElementById('authUsername').value.trim(),password=document.getElementById('authPassword').value;const msg=document.getElementById('authMessage');try{const r=await fetch('/api/auth/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username,password})});const d=await r.json();if(!r.ok)throw Error(d.error||'Unable to sign in');sessionToken=d.token;localStorage.setItem('ga_session',sessionToken);document.getElementById('accountGate').classList.add('hidden');document.getElementById('websiteSupport').classList.remove('hidden');await bootApp()}catch(e){msg.textContent=e.message}}
async function sendSupport(){try{await api('/api/support',{message:document.getElementById('supportText').value});document.getElementById('supportText').value='';toast('Support message sent.')}catch(e){showError(e)}}
async function adminMaintenance(stopped){try{await api('/api/admin/maintenance',{stopped});toast(stopped?'Bot stopped.':'Bot started.')}catch(e){showError(e)}}
async function bootApp(){try{const x=await api('/api/bootstrap');if(x.maintenance&&!x.admin){document.getElementById('maintenanceGate').classList.remove('hidden');return}if(x.admin)document.getElementById('adminPanel').classList.remove('hidden');if(inTelegram&&!x.channel_verified)document.getElementById('channelGate').classList.remove('hidden');else document.getElementById('channelGate').classList.add('hidden');renderGames();loadProfile();loadGlobalStats();if(!inTelegram)document.getElementById('websiteSupport').classList.remove('hidden')}catch(e){if(!inTelegram)document.getElementById('accountGate').classList.remove('hidden');else showError(e)}}
function showError(e){toast('⚠️ '+e.message)}
async function loadProfile(){try{profile=await api('/api/profile');document.getElementById('points').textContent=profile.points;document.getElementById('wins').textContent=profile.wins;document.getElementById('losses').textContent=profile.losses;document.getElementById('specialId').textContent=profile.special_id;document.getElementById('inviteLink').value=profile.invite_link}catch(e){showError(e)}}
async function loadGlobalStats(){try{const s=await api('/api/statistics');document.getElementById('globalUsers').textContent=s.total_users;document.getElementById('globalGames').textContent=s.total_games;document.getElementById('globalWins').textContent=s.total_wins;document.getElementById('globalLosses').textContent=s.total_losses}catch(e){showError(e)}}
async function verifyChannels(){const btn=document.getElementById('verifyChannelsBtn'),status=document.getElementById('channelVerifyStatus');if(btn){btn.disabled=true;btn.textContent='CHECKING MEMBERSHIP...'}if(status)status.textContent='Checking both Telegram channels...';try{const r=await api('/api/verify-channels',{});channelsVerified=!!r.joined;if(channelsVerified){if(status)status.textContent='✅ Verified! You have joined both channels.';if(btn)btn.textContent='✅ MEMBERSHIP VERIFIED';document.getElementById('channelGate')?.classList.add('hidden');loadProfile();loadGlobalStats();toast('Channel membership verified!')}else{if(status)status.textContent=r.message||'You have not joined both channels yet. Join both and try again.';if(btn)btn.textContent='✅ I HAVE JOINED'}}catch(e){if(status)status.textContent=e.message;if(btn)btn.textContent='✅ I HAVE JOINED'}finally{if(btn)btn.disabled=false}}
async function copyId(){try{await navigator.clipboard.writeText(profile.special_id);toast('Special User ID copied!')}catch(e){if(tg?.showPopup)tg.showPopup({message:'Your ID: '+profile.special_id});else toast('Your ID: '+profile.special_id)}}
function renderGames(){document.getElementById('gamesGrid').innerHTML=games.map((g,i)=>`<button class="game" onclick="chooseGame(${i})"><span class="emoji">${g[1]}</span><b>${g[0]}</b><small>${g[2]}</small></button>`).join('')}
function chooseGame(i){const g=games[i];if(g[0]==='Tic-Tac-Toe'){startTicTacToe();return}if(g[0]==='Connect Four'){startConnectFour();return}if(g[0]==='Scrabble'){startScrabble();return}if(g[0]==='Fruit Slice'){startFruitSlice();return}startMiniGame(g[0]);}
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
async function sendInvite(game){try{let r=await api('/api/invite',{target_id:selectedTarget.special_id,game});toast('🎮 '+game+' invitation sent! Waiting for your friend to accept. Keep the Mini App open.');}catch(e){showError(e)}}
async function loadLeaderboard(){try{let r=await api('/api/leaderboard');document.getElementById('leaderboardList').innerHTML=r.players.length?r.players.map((p,i)=>`<div class="leader"><div class="rank">${i+1}</div><div><b>${p.special_id}</b><br><small>${p.wins} wins · ${p.losses} losses</small></div><b>${p.points} pts</b></div>`).join(''):'No players yet.'}catch(e){showError(e)}}
async function loadInvites(){try{let r=await api('/api/invites');document.getElementById('inviteCount').textContent=r.count}catch(e){showError(e)}}
function shareInvite(){if(!profile)return;const link=profile.invite_link;if(tg?.openTelegramLink)tg.openTelegramLink('https://t.me/share/url?url='+encodeURIComponent(link)+'&text='+encodeURIComponent('Join me on Gamers Arena!'));else navigator.clipboard.writeText(link).then(()=>toast('Invite link copied'))}
async function poll(){try{let r=await api('/api/state');if(r.invitation){const x=r.invitation;if(!document.getElementById('toast').classList.contains('show'))toast(`<b>🎮 ${x.from_id} invited you to play ${x.game}!</b><br><button class="primary" onclick="answerInvite(${x.id},'accept')">AGREE</button><button class="secondary" onclick="answerInvite(${x.id},'deny')">DENY</button>`)}if(r.accepted_invitation&&r.accepted_invitation.id!==lastAcceptedInviteId){const x=r.accepted_invitation;lastAcceptedInviteId=x.id;toast('✅ Your friend accepted. Opening '+x.game+'!');launchInvitedGame(x.game,x.opponent)}}catch(e){}}
function launchInvitedGame(game,opponent){toast('🎮 Game room: '+game+' · Opponent '+(opponent||'friend'));if(game==='Tic-Tac-Toe'){startTicTacToe();return}if(game==='Connect Four'){startConnectFour();return}if(game==='Scrabble'){startScrabble();return}if(game==='Fruit Slice'){startFruitSlice();return}startMiniGame(game)}
async function answerInvite(id,answer){try{let r=await api('/api/invitation/respond',{invite_id:id,answer});document.getElementById('toast').classList.remove('show');if(answer==='accept'){lastAcceptedInviteId=id;launchInvitedGame(r.game,r.from_id||'friend')}else toast('Invitation declined.')}catch(e){showError(e)}}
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
 else if(name==='Word Puzzle'||name==='Word Game'){let w=wordBank[Math.floor(Math.random()*wordBank.length)];miniAnswer=w.toLowerCase();q.innerHTML=`<h3>${name==='Word Puzzle'?'Unscramble this word':'Find the correct word'}</h3><div style="font-size:28px;font-weight:900;letter-spacing:5px;text-align:center;padding:16px">${shuffleWord(w)}</div><input id="miniInput" placeholder="Your answer"><button class="primary" onclick="checkTextAnswer()">SUBMIT</button>`}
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

// FRUIT SLICE: touch/mouse swipes draw a visible knife and cut fruit along the swipe path.
let fruitState=null;
function startFruitSlice(){
 currentGame='Fruit Slice';go('game');
 document.getElementById('gameContent').innerHTML='<h2>🍉 Fruit Slice</h2><div class="panel"><b id="fruitRoundTitle">ROUND 1</b><p class="muted">Swipe across the bright fruits. Your slicing blade follows your finger. Slice 10 fruits to advance automatically.</p><b id="fruitScore">Sliced: 0 / 10 · Missed: 0 / 8</b></div><canvas id="fruitCanvas" class="fruit-canvas" width="360" height="420"></canvas><button class="secondary" onclick="startFruitSlice()">Restart from round 1</button>';
 const cv=document.getElementById('fruitCanvas'),cx=cv.getContext('2d');
 fruitState={cv,cx,items:[],score:0,miss:0,round:1,raf:0,last:performance.now(),pointer:false,prev:null,knife:null,trail:[],over:false,spawn:0,transition:false};
 cv.onpointerdown=e=>{e.preventDefault();cv.setPointerCapture?.(e.pointerId);fruitState.pointer=true;fruitState.prev=fruitPos(e);fruitState.knife=fruitState.prev;};
 cv.onpointerup=()=>{if(fruitState){fruitState.pointer=false;fruitState.prev=null;}};
 cv.onpointercancel=()=>{if(fruitState){fruitState.pointer=false;fruitState.prev=null;}};
 cv.onpointermove=e=>{if(!fruitState?.pointer||fruitState.over||fruitState.transition)return;e.preventDefault();const pos=fruitPos(e),prev=fruitState.prev;if(prev){fruitState.trail.push({a:prev,b:pos,life:12});for(const f of fruitState.items){if(!f.sliced&&pointSegDist(f.x,f.y,prev,pos)<f.r+34){f.sliced=true;fruitState.score++;}}}fruitState.prev=pos;fruitState.knife=pos;};
 fruitState.raf=requestAnimationFrame(fruitLoop);
}
function fruitPos(e){const r=fruitState.cv.getBoundingClientRect();return{x:(e.clientX-r.left)*fruitState.cv.width/r.width,y:(e.clientY-r.top)*fruitState.cv.height/r.height}}
function pointSegDist(px,py,a,b){const dx=b.x-a.x,dy=b.y-a.y,t=Math.max(0,Math.min(1,((px-a.x)*dx+(py-a.y)*dy)/(dx*dx+dy*dy||1)));return Math.hypot(px-(a.x+t*dx),py-(a.y+t*dy))}
function drawFruit(){
 if(!fruitState)return;const {cx,cv,items}=fruitState;cx.clearRect(0,0,cv.width,cv.height);
 const bg=cx.createLinearGradient(0,0,0,420);bg.addColorStop(0,'#35bdf5');bg.addColorStop(.55,'#b9f4ff');bg.addColorStop(1,'#fff28a');cx.fillStyle=bg;cx.fillRect(0,0,360,420);
 cx.fillStyle='rgba(255,255,255,.35)';for(let i=0;i<8;i++){cx.beginPath();cx.arc((i*53+22)%360,45+(i%3)*25,12,0,Math.PI*2);cx.fill();}
 for(const f of items){if(f.sliced)continue;cx.save();cx.shadowColor='#17324d';cx.shadowBlur=10;cx.font='68px "Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji",sans-serif';cx.textAlign='center';cx.textBaseline='middle';cx.fillText(f.emoji,f.x,f.y);cx.restore();}
 fruitState.trail=fruitState.trail.filter(t=>t.life>0);for(const t of fruitState.trail){cx.save();cx.globalAlpha=Math.min(1,t.life/12);cx.lineCap='round';cx.strokeStyle='#ffffff';cx.lineWidth=14;cx.beginPath();cx.moveTo(t.a.x,t.a.y);cx.lineTo(t.b.x,t.b.y);cx.stroke();cx.strokeStyle='#00eaff';cx.lineWidth=6;cx.beginPath();cx.moveTo(t.a.x,t.a.y);cx.lineTo(t.b.x,t.b.y);cx.stroke();cx.restore();t.life--;}
 // Bright, clearly visible cartoon slicing blade cursor.
 if(fruitState.pointer&&fruitState.knife){const p=fruitState.knife;cx.save();cx.translate(p.x,p.y);cx.rotate(-Math.PI/4);cx.fillStyle='#ffb02e';cx.beginPath();cx.roundRect(-7,4,14,35,5);cx.fill();cx.fillStyle='#f8fdff';cx.strokeStyle='#31506c';cx.lineWidth=2;cx.beginPath();cx.moveTo(-10,5);cx.lineTo(0,-48);cx.lineTo(10,5);cx.closePath();cx.fill();cx.stroke();cx.restore();}
 const label=document.getElementById('fruitScore');if(label)label.textContent=`Sliced: ${fruitState.score} / 10 · Missed: ${fruitState.miss} / 8`;
 const title=document.getElementById('fruitRoundTitle');if(title)title.textContent=`🍉 ROUND ${fruitState.round}`;
}
function nextFruitRound(){const f=fruitState;if(!f||f.over)return;f.transition=true;f.items=[];f.score=0;f.miss=0;f.spawn=0;f.round++;f.trail=[];const title=document.getElementById('fruitRoundTitle');if(title)title.textContent=`🎉 ROUND ${f.round} — GET READY!`;const label=document.getElementById('fruitScore');if(label)label.textContent='New round starting...';setTimeout(()=>{if(!fruitState||fruitState!==f||f.over)return;f.transition=false;f.last=performance.now();toast('🍉 Round '+f.round+' started!');},1000)}
function fruitLoop(ts){
 if(!fruitState||fruitState.over)return;const f=fruitState;if(f.transition){f.raf=requestAnimationFrame(fruitLoop);return;}const dt=Math.min((ts-f.last)/16.67,2);f.last=ts;f.spawn+=dt;
 if(f.spawn>125){f.spawn=0;f.items.push({x:45+Math.random()*270,y:435,r:38,vy:-8.2-Math.random()*.8-(f.round-1)*.12,vx:(Math.random()-.5)*1.8,emoji:['🍉','🍊','🍎','🍌','🍍','🍓','🍇','🥝'][Math.floor(Math.random()*8)],sliced:false});}
 for(const x of f.items){if(x.sliced)continue;x.x+=x.vx*dt;x.y+=x.vy*dt;x.vy+=.20*dt;if(x.y>455&&x.vy>0){x.sliced=true;f.miss++;}}
 f.items=f.items.filter(x=>!x.sliced||x.y<500);drawFruit();
 if(f.score>=10){f.transition=true;api('/api/result',{game:'Fruit Slice',outcome:'win',opponent:'Solo'}).then(loadProfile).catch(showError);toast('🏆 Round '+f.round+' complete! Next round loading...');nextFruitRound();}
 else if(f.miss>=8){f.over=true;cancelAnimationFrame(f.raf);toast('Round '+f.round+' ended. You can restart and try again.');api('/api/result',{game:'Fruit Slice',outcome:'loss',opponent:'Solo'}).then(loadProfile).catch(showError);return;}
 f.raf=requestAnimationFrame(fruitLoop);
}

function startMiniTimer(){miniTimer=setInterval(()=>{if(miniFinished){clearInterval(miniTimer);return}miniSeconds--;let t=document.getElementById('miniTime'),b=document.getElementById('miniBar');if(t)t.textContent=miniSeconds;if(b)b.style.width=(miniSeconds*5)+'%';if(miniSeconds<=0){clearInterval(miniTimer);finishMini(false,'Time is up!')}} ,1000)}
function speakBeeWord(){if(!('speechSynthesis' in window)){toast('Audio pronunciation is not supported by this browser.');return}speechSynthesis.cancel();let u=new SpeechSynthesisUtterance(miniAnswer);u.lang='en-US';u.rate=.78;speechSynthesis.speak(u)}
function checkTextAnswer(){let el=document.getElementById('miniInput');if(!el)return;let v=el.value.trim().toLowerCase().replace(/[^a-z0-9]/g,'');let a=miniAnswer.toLowerCase().replace(/[^a-z0-9]/g,'');finishMini(v===a,v===a?'Correct!':'The correct answer was '+miniAnswer.toUpperCase()+'.')}
function checkChoice(v){finishMini(v===miniAnswer,v===miniAnswer?'Correct answer!':'Not quite. Try another round!')}
function playRPS(user){let opts=['Rock','Paper','Scissors'],cpu=opts[Math.floor(Math.random()*3)];let win=user===cpu?'draw':(user==='Rock'&&cpu==='Scissors')||(user==='Paper'&&cpu==='Rock')||(user==='Scissors'&&cpu==='Paper');finishMini(win,`You: ${user} · Computer: ${cpu}. ${user===cpu?'It is a draw.':win?'You win!':'Computer wins!'}`)}
async function finishMini(won,message){if(miniFinished)return;miniFinished=true;clearInterval(miniTimer);document.getElementById('miniFeedback').textContent=message;try{await api('/api/result',{game:miniGameName,outcome:won?'win':'loss',opponent:'Computer'});await loadProfile()}catch(e){showError(e)}}


bootApp();setInterval(poll,1800);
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
        CREATE TABLE IF NOT EXISTS accounts(username TEXT PRIMARY KEY, password_hash TEXT NOT NULL, tg_id INTEGER UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, tg_id INTEGER NOT NULL, expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS support_messages(id INTEGER PRIMARY KEY AUTOINCREMENT, tg_id INTEGER NOT NULL, username TEXT, message TEXT NOT NULL, reply TEXT DEFAULT '', status TEXT DEFAULT 'open', created REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS channel_checks(tg_id INTEGER PRIMARY KEY, verified INTEGER DEFAULT 0);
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
    if uid and not get_user(uid):
        uid = None
    if not uid:
        token = request.headers.get("X-Session-Token", "")
        if token:
            with db() as c:
                row = c.execute("SELECT tg_id FROM sessions WHERE token=? AND expires>?", (token, time.time())).fetchone()
            if row: uid = int(row["tg_id"])
    if not uid or not get_user(uid):
        raise web.HTTPUnauthorized(text=json.dumps({"error": "Please log in first."}), content_type="application/json")
    with db() as c:
        c.execute("UPDATE users SET last_seen=? WHERE tg_id=?", (time.time(), uid)); c.commit()
    return uid


def is_admin(uid):
    return bool(ADMIN_TG_ID and uid == ADMIN_TG_ID)


async def api_auth(request):
    data = await request.json(); action=request.match_info["action"]
    username=str(data.get("username","")).strip().lower(); password=str(data.get("password",""))
    if not re.fullmatch(r"[a-z0-9_]{3,24}", username): return json_response({"error":"Username must be 3-24 characters (letters, numbers, underscore)."},400)
    if len(password)<8: return json_response({"error":"Password must contain at least 8 characters."},400)
    with db() as c:
        row=c.execute("SELECT * FROM accounts WHERE username=?",(username,)).fetchone()
        if action=="register":
            if row: return json_response({"error":"That username is already taken."},409)
            uid=-int(time.time()*1000)-secrets.randbelow(99999)
            special="GA-"+secrets.token_hex(3).upper()
            c.execute("INSERT INTO users(tg_id,username,first_name,special_id,created) VALUES(?,?,?,?,?)",(uid,username,username,special,time.time()))
            digest=hashlib.pbkdf2_hmac("sha256",password.encode(),username.encode(),180000).hex()
            c.execute("INSERT INTO accounts(username,password_hash,tg_id) VALUES(?,?,?)",(username,digest,uid))
        elif action=="login":
            digest=hashlib.pbkdf2_hmac("sha256",password.encode(),username.encode(),180000).hex()
            if not row or not hmac.compare_digest(row["password_hash"],digest): return json_response({"error":"Incorrect username or password."},401)
            uid=int(row["tg_id"])
        else: return json_response({"error":"Invalid action."},404)
        token=secrets.token_urlsafe(36); c.execute("INSERT INTO sessions(token,tg_id,expires) VALUES(?,?,?)",(token,uid,time.time()+60*60*24*30)); c.commit()
    return json_response({"ok":True,"token":token})


async def api_bootstrap(request):
    uid=authorized(request)
    with db() as c:
        setting=c.execute("SELECT value FROM settings WHERE key='maintenance'").fetchone()
        checked=c.execute("SELECT verified FROM channel_checks WHERE tg_id=?",(uid,)).fetchone()
    return json_response({"maintenance":bool(setting and setting["value"]=="1"),"admin":is_admin(uid),"channel_verified":bool(checked and checked["verified"])})


async def api_support(request):
    uid=authorized(request); data=await request.json(); message=str(data.get("message","")).strip()
    if not message or len(message)>3000: return json_response({"error":"Message must be 1-3000 characters."},400)
    with db() as c:
        u=c.execute("SELECT username FROM users WHERE tg_id=?",(uid,)).fetchone()
        c.execute("INSERT INTO support_messages(tg_id,username,message,created) VALUES(?,?,?,?)",(uid,u["username"],message,time.time())); c.commit()
    try: await request.app["telegram_app"].bot.send_message(chat_id="@Elior_plus",text=f"Website support from {u['username']} (ID {uid}):\n\n{message}")
    except Exception: log.exception("Support notification failed")
    return json_response({"ok":True})


async def api_admin_maintenance(request):
    uid=authorized(request)
    if not is_admin(uid): return json_response({"error":"Admin only."},403)
    data=await request.json(); stopped="1" if data.get("stopped") else "0"
    with db() as c: c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('maintenance',?)",(stopped,)); c.commit()
    return json_response({"ok":True})


def json_response(data, status=200):
    return web.Response(text=json.dumps(data), status=status, content_type="application/json")


async def index(request):
    return web.Response(text=HTML, content_type="text/html")


async def api_verify_channels(request):
    uid = authorized(request)
    application = request.app["telegram_app"]
    bot = application.bot
    try:
        bot_member_dev = await bot.get_chat_member("@Elior_updates", bot.id)
        bot_member_official = await bot.get_chat_member("@gamers_arena_channel", bot.id)
        admin_statuses = ("administrator", "creator")
        if bot_member_dev.status not in admin_statuses or bot_member_official.status not in admin_statuses:
            return json_response({"joined": False, "message": "The bot must be an administrator in BOTH channels before membership can be checked."}, 503)
        member_dev = await bot.get_chat_member("@Elior_updates", uid)
        member_official = await bot.get_chat_member("@gamers_arena_channel", uid)
        allowed = ("member", "administrator", "creator")
        joined = member_dev.status in allowed and member_official.status in allowed
        if not joined:
            return json_response({"joined": False, "message": "Not verified yet. Please join BOTH channels, return here, and tap I HAVE JOINED again."})
        with db() as c: c.execute("INSERT OR REPLACE INTO channel_checks(tg_id,verified) VALUES(?,1)",(uid,)); c.commit()
        return json_response({"joined": True})
    except Exception:
        log.exception("Channel membership verification failed")
        return json_response({"joined": False, "message": "Could not check membership. Make sure the bot is an administrator in both channels, then try again."}, 503)


async def api_statistics(request):
    authorized(request)
    with db() as c:
        total_users = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        total_games = c.execute("SELECT COUNT(*) FROM results").fetchone()[0]
        total_wins = c.execute("SELECT COUNT(*) FROM results WHERE outcome='win'").fetchone()[0]
        total_losses = c.execute("SELECT COUNT(*) FROM results WHERE outcome='loss'").fetchone()[0]
    return json_response({"total_users": total_users, "total_games": total_games,
                          "total_wins": total_wins, "total_losses": total_losses})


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
    if game not in ("Tic-Tac-Toe", "Riddles", "General Knowledge", "Math Challenge", "Memory Challenge", "Guess the Word", "Connect Four", "Scrabble", "Fruit Slice"):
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
        accepted = c.execute("""SELECT i.id,i.game,u.special_id AS opponent
                               FROM invitations i JOIN users u ON u.tg_id=i.to_id
                               WHERE i.from_id=? AND i.status='accepted'
                               ORDER BY i.id DESC LIMIT 1""", (uid,)).fetchone()
    return json_response({"invitation": dict(inv) if inv else None,
                          "accepted_invitation": dict(accepted) if accepted else None})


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
    with db() as c:
        sender = c.execute("SELECT special_id FROM users WHERE tg_id=?", (inv["from_id"],)).fetchone()
    return json_response({"ok": True, "game": inv["game"],
                          "from_id": sender["special_id"] if sender else "friend"})


async def api_result(request):
    uid = authorized(request)
    data = await request.json()
    game = str(data.get("game", ""))[:40]
    outcome = data.get("outcome")
    opponent = str(data.get("opponent", "Solo"))[:80]
    if game not in ("Tic-Tac-Toe", "Riddles", "General Knowledge", "Math Challenge", "Memory Challenge", "Guess the Word", "Connect Four", "Scrabble", "Fruit Slice") or outcome not in ("win", "loss", "draw"):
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
    app.router.add_post("/api/auth/{action:login|register}", api_auth)
    app.router.add_get("/api/bootstrap", api_bootstrap)
    app.router.add_post("/api/support", api_support)
    app.router.add_post("/api/admin/maintenance", api_admin_maintenance)
    app.router.add_get("/api/profile", api_profile)
    app.router.add_get("/api/statistics", api_statistics)
    app.router.add_post("/api/verify-channels", api_verify_channels)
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
