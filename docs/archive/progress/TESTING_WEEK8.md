# Testing Week 8: AI Chat Frontend

This guide will help you test the newly implemented AI chat frontend features.

---

## 🚀 Quick Start

### 1. Start the Backend
```bash
cd backend
source venv/bin/activate
uvicorn app.main:app --reload
```

Backend should be running at: http://localhost:8000

### 2. Start the Frontend
```bash
cd abba_support_portal_frontend
npm run dev
```

Frontend should be running at: http://localhost:5174 (or 5173)

---

## 🧪 Test Scenarios

### **Scenario 1: AI-First Chat Experience**

1. **Sign up as a new client** or login with existing credentials
2. Notice the welcome screen says: _"Start chatting with our AI assistant for instant help"_
3. See the hint: _"Need a human? You can escalate to an agent anytime"_
4. Notice the chat mode badge shows: **🤖 AI Assistant**

### **Scenario 2: AI Product Questions**

1. **Type a product question**:
   ```
   "How do I get started with the ABBA Support Portal?"
   ```

2. **Observe**:
   - Your message appears immediately (optimistic UI)
   - Purple bouncing dots appear: "AI is thinking..."
   - Input is disabled while AI processes
   - AI response streams in word-by-word (real-time!)
   - Purple message bubble with "🤖 AI Assistant" badge
   - **Sources section** appears below response (if AI used tools)

3. **Try more questions**:
   ```
   "What features are available in the chat system?"
   "How do I track my issues?"
   "What are your FAQs?"
   ```

### **Scenario 3: AI Citations & Tool Usage**

1. **Ask a question that requires documentation**:
   ```
   "Tell me about the issue tracking feature"
   ```

2. **Check the AI response for**:
   - **Sources** section with bulleted list:
     - Product documentation references
     - Relevance scores (e.g., "score: 0.89")
   - **Tools used** label showing which MCP tools were called

### **Scenario 4: Agent Escalation**

1. **Click the "Talk to Agent" button** (top right of chat area)

2. **Observe**:
   - Badge changes to: **👤 Human Agent**
   - Button changes to: "Back to AI"
   - Placeholder text changes to: _"Type your message to the agent..."_

3. **Send a message**:
   - Message goes to human agent queue (not AI)
   - No AI thinking indicator
   - Message shows as client message (blue)

4. **Click "Back to AI"** to return to AI mode

### **Scenario 5: Streaming Experience**

Watch for these streaming events:

1. **Tool Usage**:
   - When AI searches docs, you may see: `[Using tool: search_product_docs]` in console
   - Citations appear in the Sources section

2. **Progressive Text**:
   - Response appears character-by-character
   - Smooth, professional streaming experience
   - Complete message saved to database after streaming

### **Scenario 6: Error Handling**

Test error scenarios:

1. **Network Error**:
   - Disconnect internet mid-stream
   - Should show error message
   - Optimistic message removed on failure

2. **AI Service Down**:
   - If backend AI fails, error is displayed
   - User can retry or switch to agent

---

## ✅ Expected Behaviors

### **AI Mode** (default):
- ✅ Purple chat bubbles for AI
- ✅ Thinking indicator with bouncing dots
- ✅ Streaming text (word-by-word)
- ✅ Citations section (when tools used)
- ✅ Tools used label
- ✅ Placeholder: "Ask AI anything about our products..."

### **Agent Mode**:
- ✅ Blue chat bubbles for client
- ✅ No AI thinking indicator
- ✅ Messages route to human agent
- ✅ Placeholder: "Type your message to the agent..."

### **Mode Switching**:
- ✅ Seamless toggle between AI and Agent
- ✅ Badge updates immediately
- ✅ Button label changes
- ✅ Previous messages remain visible
- ✅ Context preserved

---

## 🐛 Known Issues / Expected Behaviors

1. **First Message Creation**:
   - If no conversation exists, one is created automatically
   - This is expected and correct behavior

2. **Real-time Updates**:
   - After AI responds, message appears in conversation
   - Real-time subscription picks up the new message
   - May see brief duplicate (immediately resolved)

3. **Test Users**:
   - Backend test script requires test users to be created
   - For manual testing, use signup flow to create new users

---

## 🔍 Debugging Tips

### **Check Browser Console**:
```javascript
// Should see:
"Subscribed to real-time messages"
"AI is thinking..."
"Streaming response received"
"Message saved to database"
```

### **Check Network Tab**:
- POST to `/api/messages` (save user message)
- POST to `/api/ai/chat` with `stream: true` (AI request)
- SSE stream with `data: {...}` chunks
- POST to `/api/messages` (save AI response)

### **Backend Logs**:
```bash
# Should see:
INFO: POST /api/ai/chat
INFO: Streaming AI response to conversation_id=...
INFO: Tool called: search_product_docs
INFO: AI response complete
```

---

## 📊 Testing Checklist

- [ ] Backend running at localhost:8000
- [ ] Frontend running at localhost:5174
- [ ] Can signup/login as client
- [ ] Welcome screen shows AI assistant message
- [ ] Chat mode badge shows "🤖 AI Assistant"
- [ ] AI thinking indicator appears when sending message
- [ ] AI response streams in real-time
- [ ] Citations appear in AI messages (when tools used)
- [ ] Can click "Talk to Agent" to switch modes
- [ ] Badge changes to "👤 Human Agent"
- [ ] Can switch back to AI mode
- [ ] Multiple questions work in sequence
- [ ] Real-time updates working (messages persist)
- [ ] Error states display properly

---

## 🎯 Success Criteria

**Week 8 is working if**:

1. ✅ Client can chat with AI immediately on login
2. ✅ AI responses stream in real-time
3. ✅ AI uses MCP tools (product docs, FAQs) and shows citations
4. ✅ Client can escalate to agent with one click
5. ✅ Messages are saved to database with proper metadata
6. ✅ UI is responsive and professional
7. ✅ No console errors (except expected Supabase warnings)

---

## 🚨 If Something Doesn't Work

### **AI not responding**:
1. Check backend is running
2. Check Anthropic API key in backend `.env`
3. Check browser console for errors
4. Verify `/api/ai/chat` endpoint returns 200

### **Streaming not working**:
1. Check Network tab for SSE connection
2. Verify `Content-Type: text/event-stream` in response
3. Check for CORS errors
4. Try non-streaming mode (backend test script)

### **Citations not showing**:
1. Check if AI actually used tools (console logs)
2. Verify `message.metadata.citations` exists
3. Check MessageList component rendering

### **Escalation button not working**:
1. Check `chatMode` state in Vue DevTools
2. Verify button click handler fires
3. Check badge updates in real-time

---

## 📝 Manual Testing Script

Run through this 5-minute test:

```
1. Start backend + frontend
2. Sign up as new client
3. See welcome screen with AI message
4. Send: "How do I get started?"
5. Watch AI thinking indicator
6. See streaming response
7. Check for citations
8. Click "Talk to Agent"
9. Verify badge changes
10. Send another message
11. Click "Back to AI"
12. Send AI question again
13. ✅ All working!
```

---

## 🎉 What Success Looks Like

When testing is successful, you should experience:

- **Instant AI Help**: Client gets answers in seconds
- **Professional UX**: Smooth streaming, loading states, clean UI
- **Smart Citations**: AI shows its sources
- **Easy Escalation**: One click to switch to human agent
- **Seamless Flow**: No errors, no confusion, just working

---

**Happy Testing!** 🚀

If you encounter any issues, check:
1. WEEK8_COMPLETE.md for implementation details
2. Backend logs for API errors
3. Browser console for frontend errors
4. Network tab for failed requests

Questions? The AI chat is now fully functional end-to-end!
