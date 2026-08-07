# LawAssist.ai — Full Frontend API Contract Specification

This document defines the exact contract between the React application (`/app`) and the FastAPI backend (`/api`). The React application is the source of truth.

---

## 1. Transport & Authentication Layer (`client.ts`)

| Setting | Value / Behavior |
|---|---|
| Base URL | `/api` |
| Credentials | `withCredentials: true` (HTTP-only refresh token cookie sent with all requests) |
| Auth Header | `Authorization: Bearer <accessToken>` (in-memory token managed by `tokenStore`) |
| Silent Refresh | On 401 response: if request is not `/auth/refresh` or `/auth/login`, call `POST /auth/refresh`. If refresh succeeds, retry failed request queue with new access token. If refresh fails, redirect to `/login?session=expired`. |
| Error Response Format | `{ message?: string; detail?: string }` |

---

## 2. Authentication Endpoints

### 2.1 `POST /api/auth/register`
- **Auth required**: No
- **Request Body**: `RegisterPayload` (excluding `confirmPassword` and `terms`)
  ```json
  {
    "firstName": "string (max 50)",
    "lastName": "string (max 50)",
    "email": "string (valid email)",
    "password": "string (min 8 chars)",
    "organization": "string (max 100)",
    "practiceArea": "'litigation' | 'corporate' | 'criminal' | 'family' | 'ip' | 'tax' | 'real_estate' | 'other'"
  }
  ```
- **Response Payload**: `AuthResponse` (201 Created)
  ```json
  {
    "accessToken": "string",
    "user": {
      "id": "string (UUID)",
      "email": "string",
      "firstName": "string",
      "lastName": "string",
      "fullName": "string",
      "practiceArea": "PracticeArea",
      "organization": "string",
      "plan": "'free' | 'pro' | 'max' | 'enterprise'",
      "avatarUrl": "string | null",
      "createdAt": "string (ISO 8601)",
      "emailVerified": "boolean"
    }
  }
  ```
- **Cookie Behavior**: Sets HTTP-only refresh token cookie (`lawassist_rt`).

### 2.2 `POST /api/auth/login`
- **Auth required**: No
- **Request Body**: `LoginPayload`
  ```json
  {
    "email": "string",
    "password": "string",
    "rememberMe": "boolean (optional)"
  }
  ```
- **Response Payload**: `AuthResponse` (200 OK) — Same as 2.1
- **Cookie Behavior**: Sets HTTP-only refresh token cookie (`lawassist_rt`). If `rememberMe` is true, set persistent cookie TTL (7 days); otherwise session cookie.

### 2.3 `POST /api/auth/logout`
- **Auth required**: Yes (`Authorization: Bearer <accessToken>`)
- **Request Body**: None
- **Response Payload**: 204 No Content
- **Cookie Behavior**: Clears `lawassist_rt` cookie.

### 2.4 `POST /api/auth/refresh`
- **Auth required**: No (Uses HTTP-only `lawassist_rt` cookie via `withCredentials: true`)
- **Request Body**: None
- **Response Payload**: 200 OK
  ```json
  {
    "accessToken": "string"
  }
  ```
- **Cookie Behavior**: Rotates the `lawassist_rt` cookie.

### 2.5 `GET /api/auth/me`
- **Auth required**: Yes (`Authorization: Bearer <accessToken>`)
- **Request Body**: None
- **Response Payload**: 200 OK — `User` object (same as `AuthResponse.user`).

---

## 3. Research Session Endpoints

### 3.1 `POST /api/research`
- **Auth required**: Yes
- **Request Body**: `CreateResearchPayload` (JSON)
  ```json
  {
    "caseFacts": "string (min 50, max 10000)"
  }
  ```
- **Response Payload**: 200 OK
  ```json
  {
    "sessionId": "string (UUID)"
  }
  ```

### 3.2 `POST /api/research/upload`
- **Auth required**: Yes
- **Content-Type**: `multipart/form-data`
- **Request Body**: FormData with `file` (PDF file, max 10MB)
- **Response Payload**: 200 OK
  ```json
  {
    "sessionId": "string (UUID)"
  }
  ```

### 3.3 `GET /api/research/:sessionId`
- **Auth required**: Yes
- **Path Parameters**: `sessionId` (string)
- **Response Payload**: 200 OK — `ResearchSession`
  ```json
  {
    "id": "string",
    "title": "string",
    "status": "'idle'|'understanding'|'extracting'|'querying'|'searching'|'retrieving'|'ranking'|'summarizing'|'complete'|'error'",
    "createdAt": "string (ISO 8601)",
    "updatedAt": "string (ISO 8601)",
    "caseFacts": "string | null",
    "uploadedDocument": {
      "id": "string",
      "fileName": "string",
      "fileSize": "number",
      "mimeType": "string",
      "uploadedAt": "string (ISO 8601)",
      "storageUrl": "string",
      "extractedText": "string | undefined"
    } | null,
    "aiAnalysis": {
      "caseType": "string",
      "legalIssues": "string[]",
      "relevantActs": "string[]",
      "relevantSections": "string[]",
      "keywords": "string[]",
      "searchIntent": "string",
      "optimizedQuery": "string",
      "importantFacts": "string[]"
    } | null,
    "judgments": [
      {
        "id": "string",
        "title": "string",
        "court": "string",
        "judges": "string[]",
        "citation": "string",
        "decisionDate": "string",
        "similarityScore": "number (0-100)",
        "aiSummary": "string",
        "importantParagraphs": [
          {
            "id": "string",
            "paragraphNumber": "number",
            "text": "string",
            "relevanceNote": "string"
          }
        ],
        "legalIssues": "string[]",
        "whyItMatches": "string",
        "indianKanoonUrl": "string",
        "bookmarked": "boolean"
      }
    ],
    "judgmentCount": "number",
    "errorMessage": "string | null"
  }
  ```

### 3.4 `GET /api/research`
- **Auth required**: Yes
- **Query Parameters**: `page` (number, default: 1), `limit` (number, default: 20)
- **Response Payload**: 200 OK — `PaginatedResponse<ResearchSession>`
  ```json
  {
    "data": ["ResearchSession[]"],
    "total": "number",
    "page": "number",
    "limit": "number",
    "hasMore": "boolean"
  }
  ```

### 3.5 `DELETE /api/research/:sessionId`
- **Auth required**: Yes
- **Path Parameters**: `sessionId` (string)
- **Response Payload**: 204 No Content

### 3.6 `GET /api/research/:sessionId/stream` (SSE Stream)
- **Protocol**: Server-Sent Events (EventSource)
- **Query Parameter**: `token` (`encodeURIComponent(accessToken)`)
- **Event `progress`**:
  ```json
  {
    "status": "ResearchStatus",
    "message": "string",
    "progress": "number (0-100)"
  }
  ```
- **Event `complete`**:
  ```json
  {
    "sessionId": "string",
    "judgmentCount": "number"
  }
  ```
- **Event `error`**:
  ```json
  {
    "message": "string"
  }
  ```

---

## 4. Bookmarks Endpoints

### 4.1 `GET /api/bookmarks`
- **Auth required**: Yes
- **Query Parameters**: Optional `page` (number), `limit` (number). If absent, returns unpaginated array `Bookmark[]`. If present, returns `PaginatedResponse<Bookmark>`.
- **Response Payload**: `Bookmark[]` or `PaginatedResponse<Bookmark>`

### 4.2 `POST /api/bookmarks`
- **Auth required**: Yes
- **Request Body**:
  ```json
  {
    "sessionId": "string",
    "judgmentId": "string",
    "note": "string | null (optional)",
    "collection": "string | null (optional)"
  }
  ```
- **Response Payload**: 200 OK — `Bookmark`

### 4.3 `DELETE /api/bookmarks/:bookmarkId`
- **Auth required**: Yes
- **Path Parameter**: `bookmarkId` (string)
- **Response Payload**: 204 No Content

### 4.4 `PATCH /api/bookmarks/:bookmarkId`
- **Auth required**: Yes
- **Path Parameter**: `bookmarkId` (string)
- **Request Body**: `{ "note": "string" }`
- **Response Payload**: 200 OK — `Bookmark`

---

## 5. Dashboard Endpoints

### 5.1 `GET /api/dashboard`
- **Auth required**: Yes
- **Response Payload**: 200 OK — `DashboardData`
  ```json
  {
    "recentSessions": ["ResearchSession[]"],
    "pinnedJudgments": ["Judgment[]"],
    "stats": {
      "totalSessions": "number",
      "totalJudgmentsRetrieved": "number",
      "totalBookmarks": "number",
      "creditsUsed": "number",
      "creditsTotal": "number"
    },
    "recentActivity": [
      {
        "id": "string",
        "type": "'research_created' | 'judgment_bookmarked' | 'session_shared'",
        "description": "string",
        "createdAt": "string (ISO 8601)",
        "sessionId": "string | undefined"
      }
    ]
  }
  ```

---

## 6. Profile Endpoints

### 6.1 `GET /api/profile`
- **Auth required**: Yes
- **Response Payload**: 200 OK — `User`

### 6.2 `PUT /api/profile`
- **Auth required**: Yes
- **Request Body**: `UpdateProfilePayload`
  ```json
  {
    "firstName": "string (optional)",
    "lastName": "string (optional)",
    "organization": "string (optional)",
    "practiceArea": "PracticeArea (optional)"
  }
  ```
- **Response Payload**: 200 OK — `User`

### 6.3 `GET /api/profile/credits`
- **Auth required**: Yes
- **Response Payload**: 200 OK — `CreditsInfo`
  ```json
  {
    "used": "number",
    "total": "number",
    "plan": "SubscriptionPlan",
    "resetsAt": "string (ISO 8601)"
  }
  ```
