import { Alert, Box, LinearProgress, Paper, Typography } from '@mui/material';
import KitCard from './KitCard.jsx';
import NoMatchCard from './NoMatchCard.jsx';

// One chat message. User messages are plain text; assistant messages depend on `kind`.
export default function MessageBubble({ message }) {
  const { role, kind } = message;

  if (role === 'user') {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'flex-end' }}>
        <Paper elevation={0} sx={{ bgcolor: 'primary.main', color: 'primary.contrastText', px: 2, py: 1, maxWidth: '85%' }}>
          {message.text}
        </Paper>
      </Box>
    );
  }

  return (
    <Paper variant="outlined" sx={{ p: 2 }}>
      {kind === 'pending' && (
        <Box aria-label="Thinking">
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>Picking a kit…</Typography>
          <LinearProgress />
        </Box>
      )}
      {kind === 'picked' && <KitCard result={message} />}
      {kind === 'no_match' && <NoMatchCard result={message} />}
      {kind === 'error' && <Alert severity="error">{message.message}</Alert>}
    </Paper>
  );
}
