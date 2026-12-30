import { useEffect, useMemo, useState } from 'react';
import { Upload, FileSpreadsheet, CheckCircle2, ArrowRight, ArrowLeft, Plus, X } from 'lucide-react';
import * as XLSX from 'xlsx';
import { getProjects } from '@/features/projects/api/projects';
import { bulkImportDocuments, type BulkImportDocumentItem } from '@/features/documents/api/documents';
import { toast } from 'sonner';

type ImportStep = 'upload' | 'mapping' | 'preview' | 'done';

type ExcelColumn = {
  key: string;
  header: string;
  sample?: string;
};

type ExcelSheet = {
  name: string;
  columns: ExcelColumn[];
  rows: Record<string, string | number | null>[];
};

type MappingValue = string;

type CustomColumn = {
  id: string;
  name: string;
};

const TARGET_FIELDS = [
  { key: 'code', label: 'Код документа', required: true },
  { key: 'title', label: 'Наименование', required: true },
  { key: 'discipline', label: 'Дисциплина', required: false },
  { key: 'doc_type', label: 'Тип документа', required: false },
  { key: 'revision', label: 'Ревизия', required: false },
  { key: 'status', label: 'Статус', required: false },
] as const;

function headerMatches(header: string, keywords: string[]): boolean {
  const h = header.toLowerCase();
  return keywords.some((k) => h.includes(k));
}

function guessColumnMapping(columns: ExcelColumn[]): Record<string, string> {
  const mappings: Record<string, string> = {};
  const used = new Set<string>();

  const pick = (keywords: string[], exclude?: string[]): string | null => {
    const col = columns.find((c) => {
      if (used.has(c.key)) return false;
      if (exclude && headerMatches(c.header, exclude)) return false;
      return headerMatches(c.header, keywords);
    });
    if (col) {
      used.add(col.key);
      return col.key;
    }
    return null;
  };

  mappings.code =
    pick(['owner document number', 'номер документа заказчика', '№ документа заказчика']) ??
    pick(['document number', 'номер документа', '№ документа']) ??
    '';

  mappings.title =
    pick(['english document title', 'наименование на английском']) ??
    pick(['document title', 'наименование документа', 'наименование']) ??
    pick(['russian document title', 'наименование на русском']) ??
    '';

  mappings.discipline = pick(['discipline', 'дисциплина']) ?? '';
  mappings.doc_type = pick(['vdr code', 'код vdr', 'тип документа', 'doc type']) ?? '';
  mappings.revision = pick(['revision', 'ревизия']) ?? '';
  mappings.status = pick(['reason for issue', 'причина выпуска', 'статус', 'status']) ?? '';

  return mappings;
}

function mapIssueReasonToStatus(reason: string | number | null): string {
  if (reason == null) return 'draft';
  const r = String(reason).toLowerCase();
  if (r.includes('cef')) return 'approved';
  if (r.includes('ifr') || r.includes('ifc')) return 'in_review';
  if (r.includes('can')) return 'archived';
  if (r.includes('sup')) return 'archived';
  return 'draft';
}

function getColumnKey(index: number): string {
  let key = '';
  let i = index;
  do {
    key = String.fromCharCode(65 + (i % 26)) + key;
    i = Math.floor(i / 26) - 1;
  } while (i >= 0);
  return key;
}

function cleanHeader(header: unknown): string {
  return String(header || '')
    .replace(/\r\n|\r|\n/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

async function parseExcelFile(file: File): Promise<{ sheets: ExcelSheet[] }> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();

    reader.onload = (e) => {
      try {
        const data = new Uint8Array(e.target?.result as ArrayBuffer);
        const workbook = XLSX.read(data, { type: 'array' });

        const sheets: ExcelSheet[] = workbook.SheetNames.map((sheetName) => {
          const worksheet = workbook.Sheets[sheetName];
          const jsonRows = XLSX.utils.sheet_to_json<unknown[]>(worksheet, { header: 1, defval: '' });

          const isVDR = /vendor.document.register|vdr/i.test(sheetName);
          // VDR-регистр: заголовки в 3-й строке (индекс 2), данные с 5-й (индекс 4)
          const headerRowIndex = isVDR ? 2 : 0;
          const dataStartIndex = isVDR ? 4 : 1;
          const headerRow = (jsonRows[headerRowIndex] || []).map(cleanHeader);
          const dataRows = jsonRows.slice(dataStartIndex);

          // Build columns from header row
          const columns: ExcelColumn[] = headerRow.map((header, index) => {
            const key = getColumnKey(index);
            // Find first non-empty sample value
            const sample = dataRows.find((row) => row[index] !== undefined && row[index] !== '')?.[index];
            return {
              key,
              header: header || `Col ${index + 1}`,
              sample: sample !== undefined ? String(sample) : undefined,
            };
          });

          // Build rows as Record<columnKey, value>
          const rows: Record<string, string | number | null>[] = dataRows
            .filter((row) => {
              // Пропускаем удалённые/заменённые строки в VDR
              const action = String(row[0] || '').toLowerCase();
              return !['deleted', 'superseded'].includes(action);
            })
            .map((row) => {
              const record: Record<string, string | number | null> = {};
              headerRow.forEach((_, index) => {
                const key = getColumnKey(index);
                const value = row[index];
                if (value === undefined || value === null || value === '') {
                  record[key] = null;
                } else if (typeof value === 'number') {
                  record[key] = value;
                } else if (value instanceof Date) {
                  record[key] = value.toISOString();
                } else {
                  record[key] = String(value);
                }
              });
              return record;
            });

          return { name: sheetName, columns, rows };
        });

        resolve({ sheets });
      } catch (err) {
        reject(err instanceof Error ? err : new Error('Не удалось разобрать Excel-файл'));
      }
    };

    reader.onerror = () => {
      reject(new Error('Не удалось прочитать файл'));
    };

    reader.readAsArrayBuffer(file);
  });
}

export default function ImportExcel() {
  const [step, setStep] = useState<ImportStep>('upload');
  const [filename, setFilename] = useState('');
  const [loading, setLoading] = useState(false);

  const [sheets, setSheets] = useState<ExcelSheet[]>([]);
  const [selectedSheet, setSelectedSheet] = useState<ExcelSheet | null>(null);

  const [mappings, setMappings] = useState<Record<string, MappingValue>>({});
  const [customCols, setCustomCols] = useState<CustomColumn[]>([]);
  const [newCustomColName, setNewCustomColName] = useState('');
  const [projects, setProjects] = useState<{ id: number; name: string; code?: string }[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<number | ''>('');

  useEffect(() => {
    getProjects()
      .then((data) => {
        const list = Array.isArray(data) ? data : (data as { items?: typeof projects }).items ?? [];
        setProjects(list);
      })
      .catch(() => setProjects([]));
  }, []);

  useEffect(() => {
    if (selectedSheet) {
      setMappings(guessColumnMapping(selectedSheet.columns));
    } else {
      setMappings({});
    }
  }, [selectedSheet]);

  const selectedColumns = selectedSheet?.columns ?? [];

  const mappedPreview = useMemo(() => {
    const selectedRowsData = selectedSheet?.rows ?? [];
    if (!selectedSheet) return [];

    return selectedRowsData.slice(0, 5).map((row) => {

      const result: Record<string, string | number | null> = {};

      Object.entries(mappings).forEach(([targetField, sourceColumnKey]) => {
        result[targetField] = row[sourceColumnKey] ?? null;
      });

      customCols.forEach((col) => {
        result[`custom:${col.id}`] = null;
      });

      return result;
    });
  }, [mappings, customCols, selectedSheet]);


  const requiredMissing = useMemo(() => {
    return TARGET_FIELDS
      .filter((field) => field.required)
      .some((field) => !mappings[field.key]);
  }, [mappings]);

  const handleFileChange = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    setLoading(true);
    setFilename(file.name);

    try {
      const result = await parseExcelFile(file);
      setSheets(result.sheets);
      setSelectedSheet(result.sheets[0] ?? null);
      setStep('mapping');
    } catch (err) {
      setSheets([]);
      setSelectedSheet(null);
      alert(err instanceof Error ? err.message : 'Ошибка чтения файла');
    } finally {
      setLoading(false);
    }
  };

  const handleMapChange = (targetKey: string, sourceKey: string) => {
    setMappings((prev) => ({
      ...prev,
      [targetKey]: sourceKey,
    }));
  };

  const handleAddCustomCol = () => {
    const name = newCustomColName.trim();
    if (!name) return;

    const newCol: CustomColumn = {
      id: `${Date.now()}`,
      name,
    };

    setCustomCols((prev) => [...prev, newCol]);
    setNewCustomColName('');
  };

  const handleRemoveCustomCol = (id: string) => {
    setCustomCols((prev) => prev.filter((col) => col.id !== id));
  };

  const handleImport = async () => {
    if (!selectedSheet) return;
    setLoading(true);

    try {
      const items: BulkImportDocumentItem[] = selectedSheet.rows
        .filter((row) => {
          const code = row[mappings.code];
          const title = row[mappings.title];
          return code != null && String(code).trim() !== '' && title != null && String(title).trim() !== '';
        })
        .map((row) => {
          const code = String(row[mappings.code] ?? '');
          const title = String(row[mappings.title] ?? '');
          const discipline = mappings.discipline ? String(row[mappings.discipline] ?? '') : undefined;
          const docType = mappings.doc_type ? String(row[mappings.doc_type] ?? '') : undefined;
          const statusValue = mappings.status ? mapIssueReasonToStatus(row[mappings.status]) : 'draft';

          return {
            name: title,
            number: code,
            doc_type: docType || discipline || 'specification',
            status: statusValue,
            project_id: selectedProjectId ? Number(selectedProjectId) : undefined,
          };
        });

      if (items.length === 0) {
        toast.error('Нет данных для импорта. Проверьте сопоставление колонок.');
        setLoading(false);
        return;
      }

      await bulkImportDocuments(items);
      toast.success(`Импортировано документов: ${items.length}`);
      setStep('done');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Ошибка импорта документов');
    } finally {
      setLoading(false);
    }
  };

  const resetAll = () => {
    setStep('upload');
    setSheets([]);
    setSelectedSheet(null);
    setMappings({});
    setCustomCols([]);
    setFilename('');
    setNewCustomColName('');
    setSelectedProjectId('');
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="sr-only">Импорт Excel</h1>
        <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
          Загрузка MDR / реестров документов, сопоставление колонок и предпросмотр перед импортом.
        </p>
      </div>

      <div className="rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 p-5 shadow-sm">
        <div className="flex flex-wrap items-center gap-3">
          {[
            { key: 'upload', label: 'Загрузка' },
            { key: 'mapping', label: 'Сопоставление' },
            { key: 'preview', label: 'Предпросмотр' },
            { key: 'done', label: 'Готово' },
          ].map((item, index) => {
            const active =
              (step === item.key) ||
              (step === 'mapping' && item.key === 'upload') ||
              (step === 'preview' && (item.key === 'upload' || item.key === 'mapping')) ||
              (step === 'done');

            return (
              <div key={item.key} className="flex items-center gap-3">
                <div
                  className={`flex h-9 min-w-9 items-center justify-center rounded-full px-3 text-sm font-semibold ${
                    active ? 'bg-primary-600 text-white' : 'bg-gray-100 text-gray-500'
                  }`}
                >
                  {index + 1}
                </div>
                <span className={active ? 'font-medium text-gray-900' : 'text-gray-500'}>
                  {item.label}
                </span>
                {index < 3 ? <ArrowRight size={16} className="text-gray-300" /> : null}
              </div>
            );
          })}
        </div>
      </div>

      {step === 'upload' && (
        <div className="rounded-xl border border-dashed border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 p-8 shadow-sm">
          <div className="flex flex-col items-center text-center">
            <div className="mb-4 rounded-full bg-primary-50 p-4 text-primary-600">
              <Upload size={28} />
            </div>

            <h2 className="text-lg font-semibold text-gray-900 dark:text-white">Загрузите Excel-файл</h2>
            <p className="mt-2 max-w-2xl text-sm text-gray-500 dark:text-gray-400">
              Поддерживаются MDR, реестры и ведомости. После загрузки можно выбрать лист, сопоставить колонки
              и проверить данные перед импортом.
            </p>

            <label className="mt-6 inline-flex cursor-pointer items-center gap-2 rounded-lg bg-primary-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-primary-700">
              <FileSpreadsheet size={16} />
              {loading ? 'Обработка...' : 'Выбрать файл'}
              <input type="file" accept=".xlsx,.xls,.csv" className="hidden" onChange={handleFileChange} />
            </label>

            <button
              type="button"
              className="mt-3 text-sm text-primary-600 hover:text-primary-700"
              onClick={() => {
                setSheets([]);
                setSelectedSheet(null);
                setFilename('');
                setStep('upload');
                alert('Демо-режим отключён. Загрузите реальный Excel-файл.');
              }}
            >
              Использовать демо-файл
            </button>
          </div>
        </div>
      )}

      {(step === 'mapping' || step === 'preview' || step === 'done') && (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-[300px_minmax(0,1fr)]">
          <div className="space-y-6">
            <div className="rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 p-5 shadow-sm">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-gray-500 dark:text-gray-400">Файл</h3>
              <p className="mt-2 break-all text-sm font-medium text-gray-900 dark:text-white">{filename || '—'}</p>

              <div className="mt-4">
                <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                  Проект
                </label>
                <select
                  value={selectedProjectId}
                  onChange={(e) => setSelectedProjectId(e.target.value === '' ? '' : Number(e.target.value))}
                  className="w-full rounded-lg border border-gray-300 dark:border-gray-600 px-3 py-2 text-sm outline-none focus:border-primary-500 bg-white dark:bg-gray-800 text-gray-900 dark:text-white"
                >
                  <option value="">— без проекта —</option>
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>

              <button
                type="button"
                className="mt-4 text-sm text-primary-600 hover:text-primary-700"
                onClick={resetAll}
              >
                Загрузить другой файл
              </button>
            </div>

            <div className="rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 p-5 shadow-sm">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-gray-500 dark:text-gray-400">Листы</h3>
              <div className="mt-4 space-y-2">
                {sheets.map((sheet) => {
                  const isActive = selectedSheet?.name === sheet.name;

                  return (
                    <button
                      key={sheet.name}
                      type="button"
                      onClick={() => setSelectedSheet(sheet)}
                      className={`flex w-full items-center justify-between rounded-lg border px-3 py-2 text-left text-sm ${
                        isActive
                          ? 'border-primary-300 bg-primary-50 text-primary-700'
                          : 'border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800'
                      }`}
                    >
                      <span className="font-medium">{sheet.name}</span>
                      <span className="text-xs opacity-70">{sheet.rows.length} строк</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 p-5 shadow-sm">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-gray-500 dark:text-gray-400">
                Пользовательские поля
              </h3>

              <div className="mt-4 flex gap-2">
                <input
                  value={newCustomColName}
                  onChange={(e) => setNewCustomColName(e.target.value)}
                  placeholder="Например: Зона, Блок, Подрядчик"
                  className="flex-1 rounded-lg border border-gray-300 dark:border-gray-600 px-3 py-2 text-sm outline-none focus:border-primary-500"
                />
                <button
                  type="button"
                  onClick={handleAddCustomCol}
                  className="inline-flex items-center gap-1 rounded-lg border border-gray-300 dark:border-gray-600 px-3 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800"
                >
                  <Plus size={16} />
                  Добавить
                </button>
              </div>

              {customCols.length > 0 ? (
                <div className="mt-4 flex flex-wrap gap-2">
                  {customCols.map((col) => (
                    <span
                      key={col.id}
                      className="inline-flex items-center gap-2 rounded-full bg-gray-100 dark:bg-gray-800 px-3 py-1 text-xs font-medium text-gray-700 dark:text-gray-300"
                    >
                      {col.name}
                      <button type="button" onClick={() => handleRemoveCustomCol(col.id)}>
                        <X size={12} />
                      </button>
                    </span>
                  ))}
                </div>
              ) : (
                <p className="mt-4 text-sm text-gray-400 dark:text-gray-500">Дополнительные поля пока не добавлены.</p>
              )}
            </div>
          </div>

          <div className="space-y-6">
            {step === 'mapping' && selectedSheet && (
              <div className="rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 p-5 shadow-sm">
                <div className="mb-5 flex items-center justify-between">
                  <div>
                    <h2 className="text-lg font-semibold text-gray-900 dark:text-white">Сопоставление колонок</h2>
                    <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
                      Лист: <span className="font-medium text-gray-700 dark:text-gray-300">{selectedSheet.name}</span>
                    </p>
                  </div>
                  <button
                    type="button"
                    disabled={requiredMissing}
                    onClick={() => setStep('preview')}
                    className={`rounded-lg px-4 py-2 text-sm font-medium ${
                      requiredMissing
                        ? 'cursor-not-allowed bg-gray-100 text-gray-400'
                        : 'bg-primary-600 text-white hover:bg-primary-700'
                    }`}
                  >
                    Далее
                  </button>
                </div>

                <div className="overflow-hidden rounded-xl border border-gray-200 dark:border-gray-700">
                  <table className="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
                    <thead className="bg-gray-50 dark:bg-gray-900">
                      <tr>
                        <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500 dark:text-gray-400">
                          Поле системы
                        </th>
                        <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500 dark:text-gray-400">
                          Колонка Excel
                        </th>
                        <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500 dark:text-gray-400">
                          Пример
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-200 dark:divide-gray-700 bg-white dark:bg-gray-800">
                      {TARGET_FIELDS.map((field) => {
                        const mappedKey = mappings[field.key];
                        const mappedColumn = selectedColumns.find((col) => col.key === mappedKey);

                        return (
                          <tr key={field.key}>
                            <td className="px-4 py-3">
                              <div className="font-medium text-gray-900 dark:text-white">
                                {field.label}
                                {field.required ? <span className="ml-1 text-red-500">*</span> : null}
                              </div>
                            </td>
                            <td className="px-4 py-3">
                              <select
                                value={mappings[field.key] || ''}
                                onChange={(e) => handleMapChange(field.key, e.target.value)}
                                className="w-full rounded-lg border border-gray-300 dark:border-gray-600 px-3 py-2 text-sm outline-none focus:border-primary-500"
                              >
                                <option value="">Не выбрано</option>
                                {selectedColumns.map((col) => (
                                  <option key={col.key} value={col.key}>
                                    {col.header}
                                  </option>
                                ))}
                              </select>
                            </td>
                            <td className="px-4 py-3 text-sm text-gray-500 dark:text-gray-400">
                              {mappedColumn?.sample || '—'}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>

                {requiredMissing ? (
                  <p className="mt-4 text-sm text-amber-600">
                    Заполни обязательные сопоставления: Код документа и Наименование.
                  </p>
                ) : null}
              </div>
            )}

            {(step === 'preview' || step === 'done') && selectedSheet && (
              <div className="rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 p-5 shadow-sm">
                <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-semibold text-gray-900 dark:text-white">Предпросмотр импорта</h2>
                    <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
                      Проверка первых строк перед загрузкой в систему.
                    </p>
                  </div>

                  <div className="flex gap-2">
                    {step !== 'done' && (
                      <button
                        type="button"
                        onClick={() => setStep('mapping')}
                        className="inline-flex items-center gap-2 rounded-lg border border-gray-300 dark:border-gray-600 px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800"
                      >
                        <ArrowLeft size={16} />
                        Назад
                      </button>
                    )}

                    {step !== 'done' && (
                      <button
                        type="button"
                        onClick={handleImport}
                        disabled={loading}
                        className="inline-flex items-center gap-2 rounded-lg bg-primary-600 px-4 py-2 text-sm font-medium text-white hover:bg-primary-700 disabled:opacity-60"
                      >
                        <CheckCircle2 size={16} />
                        {loading ? 'Импорт...' : 'Импортировать'}
                      </button>
                    )}
                  </div>
                </div>

                <div className="overflow-hidden rounded-xl border border-gray-200 dark:border-gray-700">
                  <table className="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
                    <thead className="bg-gray-50 dark:bg-gray-900">
                      <tr>
                        {Object.keys(mappedPreview[0] || {}).map((key) => (
                          <th
                            key={key}
                            className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500 dark:text-gray-400"
                          >
                            {key}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-200 dark:divide-gray-700 bg-white dark:bg-gray-800">
                      {mappedPreview.map((row, rowIndex) => (
                        <tr key={rowIndex}>
                          {Object.entries(row).map(([key, value]) => (
                            <td key={key} className="px-4 py-3 text-sm text-gray-700 dark:text-gray-300">
                              {value === null ? '—' : String(value)}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {step === 'done' ? (
                  <div className="mt-5 rounded-xl border border-green-200 bg-green-50 p-4">
                    <div className="flex items-start gap-3">
                      <div className="mt-0.5 text-green-600">
                        <CheckCircle2 size={20} />
                      </div>
                      <div>
                        <h3 className="font-semibold text-green-800">Импорт завершён</h3>
                        <p className="mt-1 text-sm text-green-700">
                          Данные успешно подготовлены и загружены. Можешь начать новый импорт или перейти к реестру документов.
                        </p>

                        <div className="mt-4 flex gap-2">
                          <button
                            type="button"
                            onClick={resetAll}
                            className="rounded-lg border border-green-300 bg-white dark:bg-gray-800 px-4 py-2 text-sm font-medium text-green-800 hover:bg-green-100"
                          >
                            Новый импорт
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                ) : null}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}