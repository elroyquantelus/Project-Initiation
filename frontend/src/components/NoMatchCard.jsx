import { Alert, List, ListItem, ListItemText, Typography } from '@mui/material';

// Shown when no verified kit fits. Lists what is available instead of guessing.
export default function NoMatchCard({ result }) {
  const { reason, available = [], unverifiedCount = 0 } = result;
  return (
    <>
      <Alert severity="info" sx={{ mb: 1 }}><strong>No kit fits.</strong> {reason}</Alert>
      {available.length > 0 && (
        <>
          <Typography variant="body2" color="text.secondary">Verified kits I can offer:</Typography>
          <List dense disablePadding>
            {available.map((k) => (
              <ListItem key={k.id} disableGutters><ListItemText primary={k.name} /></ListItem>
            ))}
          </List>
        </>
      )}
      {unverifiedCount > 0 && (
        <Typography variant="body2" color="text.secondary">
          {unverifiedCount} more kit{unverifiedCount === 1 ? ' is' : 's are'} not verified yet, so I do not offer
          {unverifiedCount === 1 ? ' it' : ' them'}.
        </Typography>
      )}
    </>
  );
}
