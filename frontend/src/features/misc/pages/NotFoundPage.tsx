import { Link } from 'react-router-dom';
import { AppShell } from '../../../components/layout';
import { Button, EmptyState } from '../../../components/ui';

export function NotFoundPage() {
  return (
    <AppShell>
      <div className="py-12">
        <EmptyState
          icon="triangle-exclamation"
          title="Page Not Found (404)"
          description="This page doesn't exist."
          action={
            <Link to="/">
              <Button variant="primary" size="sm" rightIcon="arrow-right">
                Go to your channels
              </Button>
            </Link>
          }
        />
      </div>
    </AppShell>
  );
}
