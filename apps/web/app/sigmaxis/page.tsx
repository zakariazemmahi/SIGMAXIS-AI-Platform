'use client';

/**
 * SIGMAXIS page — Redirigé vers /workspaces
 * 
 * Toutes les fonctionnalités de SIGMAXIS ont été fusionnées dans /workspaces.
 * Cette page redirige automatiquement vers la page des workspaces.
 */

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';

export default function SigmaxisRedirect() {
  const router = useRouter();

  useEffect(() => {
    // Redirection immédiate vers /workspaces
    router.replace('/workspaces');
  }, [router]);

  return (
    <div className="min-h-screen bg-gray-950 flex items-center justify-center">
      <div className="text-center">
        <div className="h-10 w-10 mx-auto animate-spin rounded-full border-4 border-blue-500 border-t-transparent mb-4" />
        <p className="text-gray-400 text-sm">Redirection vers Workspaces...</p>
        <p className="text-gray-600 text-xs mt-2">
          La plateforme SIGMAXIS est maintenant intégrée dans les Workspaces
        </p>
      </div>
    </div>
  );
}
