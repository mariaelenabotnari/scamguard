export type ExportFormat = 'csv' | 'json';
export type ExportScope = 'groups' | 'channels';

export interface ExportQuotaDto {
  maxRowsPerExport: number;
  dailyExportsLimit: number;
  dailyExportsUsed: number;
}
