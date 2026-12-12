import { api } from './api';

export async function readInvoice(file: File, target?: string): Promise<string> {
  if (!file.size || file.size > 2 * 1024 * 1024) throw new Error('Choose a non-empty file up to 2 MiB.');
  if (/\.txt$/i.test(file.name)) return file.text();
  if (!/\.pdf$/i.test(file.name)) throw new Error('Choose a PDF or TXT invoice.');
  const encoded = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error('Could not read the file.'));
    reader.onload = () => resolve(String(reader.result).split(',')[1]);
    reader.readAsDataURL(file);
  });
  const result = await api<{content: string}>('/documents/pdf-preview', 'POST', {
    encoded, target_id: target ?? null,
  });
  return result.content;
}
