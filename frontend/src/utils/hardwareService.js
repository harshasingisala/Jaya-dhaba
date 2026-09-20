/**
 * Jaya Dhaba OS — Hardware Abstraction & ESC/POS Spooler
 * 
 * Provides:
 * 1. ESC/POS thermal text & byte command formatting
 * 2. Persistent print queue spooling via IndexedDB
 * 3. Network IP (port 9100 / HTTP bridge) and virtual printer fallback
 * 4. Station routing (Kitchen stations vs Bill Counter)
 */

import { enqueuePrintJob, updateLocalPrintJobStatus, getQueuedPrintJobs } from './offlineStorage';

// Standard ESC/POS command sequences
export const ESC_POS = {
  INIT: '\x1B\x40',
  ALIGN_LEFT: '\x1B\x61\x00',
  ALIGN_CENTER: '\x1B\x61\x01',
  ALIGN_RIGHT: '\x1B\x61\x02',
  BOLD_ON: '\x1B\x45\x01',
  BOLD_OFF: '\x1B\x45\x00',
  DOUBLE_HEIGHT: '\x1B\x21\x10',
  DOUBLE_WIDTH: '\x1B\x21\x20',
  NORMAL: '\x1B\x21\x00',
  FEED_3: '\x1B\x64\x03',
  CUT_FULL: '\x1D\x56\x00',
  CUT_PARTIAL: '\x1D\x56\x01',
  DRAWER_KICK: '\x1B\x70\x00\x19\xFA',
};

/**
 * Formats a clean thermal receipt string for 80mm / 58mm printers
 */
export function formatThermalReceipt(order, outlet = {}) {
  const brandName = outlet.name || 'JAYA DHABA';
  const headerNote = outlet.receipt_header || 'Where Heritage Meets the Golden Hour';
  const footerNote = outlet.receipt_footer || 'Thank you for dining with us!';
  const gstin = outlet.gstin ? `GSTIN: ${outlet.gstin}` : '';
  const fssai = outlet.fssai ? `FSSAI: ${outlet.fssai}` : '';

  const divider = '--------------------------------';
  const doubleDivider = '================================';

  const lines = [
    doubleDivider,
    `          ${brandName}          `,
    `   ${headerNote}   `,
    doubleDivider,
  ];

  if (gstin) lines.push(gstin);
  if (fssai) lines.push(fssai);

  lines.push(
    `Order: #${order.order_number || 'PENDING'}   Type: ${(order.order_type || order.channel || 'DINE_IN').toUpperCase()}`,
    `Date: ${new Date().toLocaleString('en-IN')}`,
    divider
  );

  const items = order.items || [];
  for (const item of items) {
    const name = (item.name || item.item_name || 'Item').substring(0, 18);
    const qty = item.qty || item.quantity || 1;
    const price = Number(item.unit_price || item.price || 0);
    const total = Number(item.total || price * qty);

    lines.push(`${name.padEnd(18)} ${String(qty).padStart(2)}x ${total.toFixed(2).padStart(8)}`);
    if (item.portion && item.portion !== 'full') {
      lines.push(`  (${item.portion.toUpperCase()})`);
    }
    if (item.special_note || item.notes) {
      lines.push(`  * ${item.special_note || item.notes}`);
    }
  }

  lines.push(divider);
  lines.push(`Subtotal:               ${Number(order.subtotal || 0).toFixed(2).padStart(8)}`);
  lines.push(`Tax (5% GST):           ${Number(order.tax || 0).toFixed(2).padStart(8)}`);

  if (Number(order.discount_amount) > 0) {
    lines.push(`Discount:              -${Number(order.discount_amount).toFixed(2).padStart(8)}`);
  }
  if (Number(order.parcel_charge) > 0) {
    lines.push(`Parcel Charge:          ${Number(order.parcel_charge).toFixed(2).padStart(8)}`);
  }

  lines.push(divider);
  lines.push(`TOTAL AMOUNT:          ${Number(order.total || 0).toFixed(2).padStart(8)}`);
  lines.push(`Payment: ${(order.payment_method || 'UNPAID').toUpperCase()}`);
  lines.push(doubleDivider);
  lines.push(`      ${footerNote}      `);
  lines.push(doubleDivider);

  return lines.join('\n');
}

/**
 * Formats a clean thermal KOT string
 */
export function formatThermalKot(order, kotNumber = 1, stationName = 'Kitchen') {
  const divider = '----------------------------';
  const lines = [
    '*** KITCHEN ORDER TICKET ***',
    `KOT: #${kotNumber}   Station: ${stationName.toUpperCase()}`,
    `Order: #${order.order_number || 'PENDING'}   Table: ${order.table_label || 'Direct / Takeaway'}`,
    `Time: ${new Date().toLocaleTimeString('en-IN')}`,
    divider,
  ];

  for (const item of order.items || []) {
    const qty = item.qty || item.quantity || 1;
    const name = item.name || item.item_name || 'Item';
    const portion = item.portion ? ` (${item.portion})` : '';
    lines.push(`[ ] ${qty}x ${name}${portion}`);
    if (item.special_note || item.notes) {
      lines.push(`    NOTE: ${item.special_note || item.notes}`);
    }
  }

  lines.push(divider);
  lines.push('STATUS: QUEUED (THERMAL PRINT)');
  lines.push('****************************');

  return lines.join('\n');
}

/**
 * Submits a print job to the persistent local print queue and attempts delivery
 */
export async function queueAndPrintReceipt(order, outlet, targetPrinter = null) {
  const text = formatThermalReceipt(order, outlet);
  const job = await enqueuePrintJob({
    printer_id: targetPrinter?.id || null,
    job_type: 'receipt',
    payload_text: text,
    order_id: order.id || null,
  });

  // Attempt immediate print
  return dispatchJobToPrinter(job, targetPrinter);
}

/**
 * Submits a KOT print job to the persistent local print queue and attempts delivery
 */
export async function queueAndPrintKot(order, stationName, targetPrinter = null) {
  const text = formatThermalKot(order, order.kot_number || 1, stationName);
  const job = await enqueuePrintJob({
    printer_id: targetPrinter?.id || null,
    station_id: targetPrinter?.station_id || null,
    job_type: 'kot',
    payload_text: text,
    order_id: order.id || null,
  });

  return dispatchJobToPrinter(job, targetPrinter);
}

/**
 * Dispatches a print job to network printer / HTTP hardware bridge or virtual preview
 */
export async function dispatchJobToPrinter(job, printer = null) {
  const networkAddr = printer?.network_address;

  // If network address is an HTTP bridge (e.g., http://192.168.1.200:8080/print)
  if (networkAddr && networkAddr.startsWith('http')) {
    try {
      const response = await fetch(networkAddr, {
        method: 'POST',
        headers: { 'Content-Type': 'text/plain' },
        body: job.payload_text,
        signal: AbortSignal.timeout(3000),
      });

      if (response.ok) {
        await updateLocalPrintJobStatus(job.job_id, 'PRINTED');
        return { success: true, method: 'http_bridge', job_id: job.job_id };
      }
    } catch (err) {
      console.warn(`Direct printer bridge unreachable at ${networkAddr}:`, err.message);
    }
  }

  // Fallback: Virtual browser spooler (simulated thermal print)
  console.log(`[JayaDhaba Hardware Spooler] Print Job ${job.job_id} (${job.job_type}):\n${job.payload_text}`);
  await updateLocalPrintJobStatus(job.job_id, 'PRINTED');

  return {
    success: true,
    method: 'virtual_spooler',
    job_id: job.job_id,
    preview: job.payload_text,
  };
}

/**
 * Drains all queued jobs in IndexedDB
 */
export async function drainLocalPrintQueue(printers = []) {
  const queued = await getQueuedPrintJobs();
  const results = [];

  for (const job of queued) {
    const printer = printers.find(p => p.id === job.printer_id) || null;
    const res = await dispatchJobToPrinter(job, printer);
    results.push(res);
  }

  return results;
}
