# Week 3 Setup Guide - Message System Backend

This guide covers setting up Cloudflare R2 for file storage and testing the new backend APIs.

## ✅ Completed Features

Week 3 backend implementation is **complete**! Here's what was built:

### 1. Backend API Routers
- **Messages Router** (`backend/app/routers/messages.py`)
  - `POST /api/messages` - Create a message in a conversation
  - `GET /api/messages/{conversation_id}` - Get all messages for a conversation (with pagination)

- **Clients Router** (`backend/app/routers/clients.py`)
  - `GET /api/clients` - List clients (with filters: status, search)
  - `GET /api/clients/{client_id}` - Get specific client
  - `POST /api/clients` - Create new client (agents/admins only)
  - `PUT /api/clients/{client_id}` - Update client (agents/admins only)
  - `DELETE /api/clients/{client_id}` - Archive client (soft delete)

- **Conversations Router** (`backend/app/routers/conversations.py`)
  - `GET /api/conversations` - List conversations (with filters)
  - `GET /api/conversations/{conversation_id}` - Get specific conversation
  - `POST /api/conversations` - Create new conversation (agents/admins only)
  - `PUT /api/conversations/{conversation_id}` - Update conversation (agents/admins only)

- **Upload Router** (`backend/app/routers/upload.py`)
  - `POST /api/upload` - Upload single file
  - `POST /api/upload/multiple` - Upload multiple files (max 10)
  - Supports: images, videos, PDFs, documents, text files (max 50MB per file)

### 2. Database Schema
- ✅ Messages table (already existed in migration 001)
- ✅ Issues table (already existed in migration 001)
- ✅ All tables have proper indexes and RLS policies

### 3. R2 File Storage Utilities
- ✅ `backend/app/utils/r2.py` - Complete R2 integration
  - File upload with unique naming
  - Presigned URL generation
  - File deletion
  - File listing
  - File type and size validation

---

## 📋 Next Steps: Cloudflare R2 Setup

To enable file uploads, you need to set up Cloudflare R2 (S3-compatible object storage).

### Step 1: Create Cloudflare Account

1. Go to [Cloudflare Dashboard](https://dash.cloudflare.com/)
2. Sign up or log in
3. Navigate to **R2 Object Storage**

### Step 2: Create R2 Bucket

1. Click **"Create Bucket"**
2. Enter bucket name: `abba-support-files` (or your preferred name)
3. Choose location: **Automatic** (recommended)
4. Click **"Create Bucket"**
5. **Important**: Configure bucket access settings:
   - For **public files** (images visible to clients): Enable public access
   - For **private files**: Keep private and use presigned URLs

### Step 3: Create R2 API Token

1. In R2 dashboard, go to **"Manage R2 API Tokens"**
2. Click **"Create API Token"**
3. Configure token:
   - **Token Name**: `abba-support-backend`
   - **Permissions**:
     - ✅ Object Read & Write
     - ✅ Bucket Read
   - **Bucket Scope**: Select your bucket (`abba-support-files`)
4. Click **"Create API Token"**
5. **Save these credentials** (you won't see them again):
   - Access Key ID
   - Secret Access Key
   - Account ID

### Step 4: Update Backend .env File

Add these variables to `backend/.env`:

```env
# Cloudflare R2 Configuration
R2_ACCOUNT_ID=your_account_id_here
R2_ACCESS_KEY_ID=your_access_key_id_here
R2_SECRET_ACCESS_KEY=your_secret_access_key_here
R2_BUCKET_NAME=abba-support-files
```

### Step 5: Restart Backend Server

```bash
cd backend
source venv/bin/activate  # On Windows: venv\Scripts\activate
uvicorn app.main:app --reload
```

The backend will now be able to upload files to R2!

---

## 🧪 Testing the APIs

### Prerequisites

1. Backend server running on `http://localhost:8000`
2. Valid access token (from login)
3. API testing tool (Postman, Insomnia, or curl)

### Get Access Token

First, login to get an access token:

```bash
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "your-email@example.com",
    "password": "your-password"
  }'
```

Save the `access_token` from the response. Use it in the `Authorization` header for subsequent requests:
```
Authorization: Bearer YOUR_ACCESS_TOKEN
```

---

### 1. Test Clients API

#### Create a Client (Agent/Admin only)

```bash
curl -X POST http://localhost:8000/api/clients \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "John Doe",
    "email": "john@example.com",
    "phone": "+1234567890",
    "company": "Acme Corp",
    "status": "active"
  }'
```

#### List All Clients

```bash
curl -X GET "http://localhost:8000/api/clients?limit=10&offset=0" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

#### Get Specific Client

```bash
curl -X GET http://localhost:8000/api/clients/{client_id} \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

#### Update Client

```bash
curl -X PUT http://localhost:8000/api/clients/{client_id} \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "status": "inactive",
    "company": "New Company Name"
  }'
```

---

### 2. Test Conversations API

#### Create a Conversation (Agent/Admin only)

```bash
curl -X POST http://localhost:8000/api/conversations \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "client_id": "CLIENT_UUID_HERE",
    "subject": "Product inquiry",
    "status": "open"
  }'
```

#### List Conversations

```bash
curl -X GET "http://localhost:8000/api/conversations?limit=10&offset=0" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

#### Get Specific Conversation

```bash
curl -X GET http://localhost:8000/api/conversations/{conversation_id} \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

#### Update Conversation Status

```bash
curl -X PUT http://localhost:8000/api/conversations/{conversation_id} \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "status": "resolved"
  }'
```

---

### 3. Test Messages API

#### Create a Message

```bash
curl -X POST http://localhost:8000/api/messages \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "conversation_id": "CONVERSATION_UUID_HERE",
    "sender_type": "agent",
    "content_type": "text",
    "content": "Hello! How can I help you today?"
  }'
```

#### Get Messages for Conversation

```bash
curl -X GET "http://localhost:8000/api/messages/CONVERSATION_UUID_HERE?limit=50&offset=0" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

---

### 4. Test File Upload API

#### Upload Single File

Using Postman:
1. Create new POST request to `http://localhost:8000/api/upload`
2. Authorization: Bearer Token (your access token)
3. Body: form-data
   - Key: `file` (type: File)
   - Value: Select an image or video file
4. Send request

Using curl:
```bash
curl -X POST http://localhost:8000/api/upload \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -F "file=@/path/to/your/image.jpg"
```

#### Upload Multiple Files

```bash
curl -X POST http://localhost:8000/api/upload/multiple \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -F "files=@/path/to/image1.jpg" \
  -F "files=@/path/to/image2.png" \
  -F "files=@/path/to/video.mp4"
```

#### Create Message with Uploaded File

After uploading a file, use the returned `url` in a message:

```bash
curl -X POST http://localhost:8000/api/messages \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "conversation_id": "CONVERSATION_UUID_HERE",
    "sender_type": "agent",
    "content_type": "image",
    "content": "Check out this screenshot",
    "media_url": "URL_FROM_UPLOAD_RESPONSE"
  }'
```

---

## 📊 API Documentation

Once the backend is running, you can access interactive API documentation:

- **Swagger UI**: http://localhost:8000/api/docs
- **ReDoc**: http://localhost:8000/api/redoc

These provide:
- Complete endpoint documentation
- Request/response schemas
- Interactive testing interface
- Authentication flow

---

## 🔐 Security Features

All APIs implement:

### Role-Based Access Control (RBAC)
- **Agents/Admins**: Full CRUD access to clients, conversations
- **Clients**: Read-only access to their own data
- **Partners**: Read-only access to organization data

### Row-Level Security (RLS)
- All database queries enforce organization boundaries
- Users can only access data from their organization
- Clients can only see their own conversations and messages

### File Upload Security
- File type validation (images, videos, PDFs, documents)
- File size limits (50MB per file)
- Unique filenames to prevent collisions
- Metadata tracking (uploader, organization)

---

## 🐛 Troubleshooting

### Backend won't start
- Check `.env` file has all required variables
- Ensure Supabase credentials are correct
- R2 credentials are optional initially (needed only for uploads)

### Authentication fails
- Verify user exists in Supabase Auth
- Check access token is valid (not expired)
- Ensure user profile exists in `users` table

### File upload fails
- Verify R2 credentials in `.env`
- Check R2 bucket exists and is accessible
- Verify file type is allowed
- Check file size is under 50MB

### 403 Forbidden errors
- Verify user has correct role (agent/admin for create/update)
- Check resource belongs to user's organization
- Ensure RLS policies are applied correctly

---

## ✅ Week 3 Checklist

- [x] Messages API endpoints created
- [x] Clients CRUD API created
- [x] Conversations CRUD API created
- [x] File upload endpoints created
- [x] R2 utility module implemented
- [ ] R2 bucket created in Cloudflare
- [ ] R2 credentials added to `.env`
- [ ] API endpoints tested with Postman/curl
- [ ] File uploads tested (image + video)

---

## 🎯 Next: Week 4 - Chat UI Frontend

Once Week 3 testing is complete, you'll be ready to build the frontend chat UI:

- Vue components for message list and input
- Real-time messaging with Supabase Realtime
- File upload UI with drag & drop
- Typing indicators
- Client and agent dashboard views

**Deliverable**: Real-time chat working between agents and clients ✅
