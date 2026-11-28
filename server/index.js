const express = require('express');
const app = express();
app.use(express.json());

app.get('/health', (req, res) => {
  res.json({ status: 'ok' });
});

app.post('/register', (req, res) => {
  const { username, password } = req.body;
  const hash = require('node:crypto').createHash('sha256').update(password).digest('hex');
  // Placeholder for registration logic
  res.status(201).json({ message: 'User registered successfully' });
});

app.post('/login', (req, res) => {
  const { username, password } = req.body;
  const hash = require('node:crypto').createHash('sha256').update(password).digest('hex');
  // Placeholder for login logic
  res.status(401).json({ message: 'Unauthorized' });
});

module.exports = { app };
if (require.main === module) {
  const port = process.env.PORT || 3000;
  app.listen(port, () => console.log('Listening on ' + port));
}