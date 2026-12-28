# TaskPay authentication

TaskPay uses standalone email and password auth. Sessions are stored in MongoDB and sent as an HTTP-only `session_token` cookie. The previous Emergent Google OAuth flow (`auth.emergentagent.com` and `demobackend.emergentagent.com`) is not used and will not work outside Emergent.

Google login is not included. To add it later you would need a Google Cloud OAuth client, authorized JavaScript origins for `https://task-pay.eu` and `https://www.task-pay.eu`, and a backend callback that creates the same local session cookie.

## Create a test session in MongoDB

```bash
mongosh "$MONGO_URL" --eval "
use('taskpay');
var userId = 'test-user-' + Date.now();
var sessionToken = 'test_session_' + Date.now();
db.users.insertOne({
  user_id: userId,
  email: 'test.user.' + Date.now() + '@example.com',
  name: 'Test User',
  nickname: 'TestNick' + Date.now(),
  picture: null,
  points: 100,
  payout_method: 'blik',
  payout_details: '123456789',
  role: 'user',
  is_blocked: false,
  created_at: new Date().toISOString()
});
db.user_sessions.insertOne({
  user_id: userId,
  session_token: sessionToken,
  expires_at: new Date(Date.now() + 7*24*60*60*1000).toISOString(),
  created_at: new Date().toISOString()
});
print('Session token: ' + sessionToken);
print('User ID: ' + userId);
"
```

## Call the API

```bash
curl -X GET "https://YOUR-BACKEND.onrender.com/api/auth/me" \
  -H "Authorization: Bearer YOUR_SESSION_TOKEN"
```

Cookie-based browser requests from `https://task-pay.eu` require:

- `CORS_ORIGINS` including `https://task-pay.eu` and `https://www.task-pay.eu`
- `COOKIE_SECURE=true` and `COOKIE_SAMESITE=none`
- `axios` `withCredentials: true` (already set in the frontend)

## Checklist

- [ ] User document has `user_id`
- [ ] Session `user_id` matches the user
- [ ] Queries that return documents to the client use `{"_id": 0}`
- [ ] `/api/auth/me` returns user data (not 401/404)
- [ ] Dashboard loads without redirect after login
