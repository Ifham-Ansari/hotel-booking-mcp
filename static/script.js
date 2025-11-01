const chat = document.getElementById('chat');
const form = document.getElementById('userForm');
const input = document.getElementById('userInput');
const newBookingBtn = document.getElementById('newBookingBtn');
const sessionListEl = document.getElementById('sessionList');

let sessions = {};  // { sessionId: [messages] }
let currentSession = null;

// Add message to chat
function addMessage(text, cls='bot', isTyping=false){
  const el = document.createElement('div');
  el.className = 'message ' + (cls==='user'?'user':'bot');
  if(isTyping){
    el.classList.add('typing');
    el.innerHTML = '<span></span><span></span><span></span>';
  } else { el.textContent = text; }
  chat.appendChild(el);
  requestAnimationFrame(()=>{
    chat.scrollTo({top: chat.scrollHeight, behavior:'smooth'});
  });
  return el;
}

// Render messages for current session
function renderMessages(){
  chat.innerHTML = '';
  if(!currentSession) return;
  sessions[currentSession].forEach(msg=>{
    addMessage(msg.text, msg.role);
  });
}

// Start a new booking session
function startNewBooking(){
  const sessionId = crypto.randomUUID();
  sessions[sessionId] = [];
  currentSession = sessionId;

  // Add to sidebar
  const li = document.createElement('li');
  li.textContent = `Booking ${Object.keys(sessions).length}`;
  li.dataset.id = sessionId;
  li.classList.add('active');
  sessionListEl.querySelectorAll('li').forEach(el=>el.classList.remove('active'));
  sessionListEl.appendChild(li);

  // Click handler to switch session
  li.addEventListener('click', ()=>{ switchSession(sessionId); });

  // Add welcome message
  sessions[sessionId].push({role:'bot', text:'🌟 Welcome to our hotel booking service! I’m here to help you find and book the perfect room for your stay 😊'});
  renderMessages();
}

// Switch session
function switchSession(sessionId){
  currentSession = sessionId;
  sessionListEl.querySelectorAll('li').forEach(el=>{
    el.classList.toggle('active', el.dataset.id===sessionId);
  });
  renderMessages();
}

// Handle user message submission
form.addEventListener('submit', async e=>{
  e.preventDefault();
  const text = input.value.trim();
  if(!text || !currentSession) return;

  // Add user message
  sessions[currentSession].push({role:'user', text});
  renderMessages();
  input.value = '';

  // Show typing
  const typingEl = addMessage('', 'bot', true);

  // Call backend
  const res = await fetch('/api/mcp',{
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body: JSON.stringify({message:text, session_id:currentSession})
  });
  const data = await res.json();

  typingEl.remove();
  sessions[currentSession].push({role:'bot', text:data.reply});
  renderMessages();
});

// New Booking button
newBookingBtn.addEventListener('click', ()=> startNewBooking());

// Start first session on page load
window.addEventListener('DOMContentLoaded', ()=> startNewBooking());
