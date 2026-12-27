import type { ExportFormat, ExportQuotaDto, ExportScope } from '../dtos/export.dto';
import { httpClient } from '../lib/api/http-client';

export const exportService = {
  quota: () => httpClient.get<ExportQuotaDto>('/export/quota'),
  /** Creates the file on the server and saves it on this computer. Returns its name. */
  async download(scope: ExportScope, format: ExportFormat): Promise<string> {
    const blob = await httpClient.download(`/export/download?scope=${scope}&format=${format}`);
    const day = new Date().toISOString().slice(0, 10);
    const name = `scamguard_${scope === 'groups' ? 'shared_messages' : scope}_${day}.${format}`;
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = name;
    link.click();
    URL.revokeObjectURL(link.href);
    return name;
  },
};
