/**
 * Browser-side ZIP archive builder for folder uploads.
 * Uses native CompressionStream('deflate-raw') when available and falls back
 * to uncompressed STORE entries.
 */

const CRC32_TABLE = (() => {
  const table = new Uint32Array(256)
  for (let i = 0; i < 256; i += 1) {
    let c = i
    for (let j = 0; j < 8; j += 1) {
      c = (c & 1) !== 0 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
    }
    table[i] = c >>> 0
  }
  return table
})()

function crc32(bytes: Uint8Array): number {
  let crc = 0xffffffff
  for (let i = 0; i < bytes.length; i += 1) {
    crc = CRC32_TABLE[(crc ^ bytes[i]) & 0xff] ^ (crc >>> 8)
  }
  return (crc ^ 0xffffffff) >>> 0
}

async function deflateRaw(bytes: Uint8Array): Promise<{ method: number; data: Uint8Array }> {
  if (typeof CompressionStream === 'undefined' || bytes.length === 0) {
    return { method: 0, data: bytes }
  }
  try {
    const stream = new Blob([bytes]).stream().pipeThrough(new CompressionStream('deflate-raw'))
    const compressed = new Uint8Array(await new Response(stream).arrayBuffer())
    if (compressed.length < bytes.length) {
      return { method: 8, data: compressed }
    }
  } catch {
    // Fall back to STORE if deflate-raw is unsupported.
  }
  return { method: 0, data: bytes }
}

export async function buildZipFromFolderFiles(files: File[], folderName: string): Promise<File> {
  const encoder = new TextEncoder()
  const localChunks: Uint8Array[] = []
  const centralChunks: Uint8Array[] = []
  let offset = 0

  for (const file of files) {
    const rawPath = (file.webkitRelativePath || file.name).replace(/\\/g, '/')
    const parts = rawPath.split('/').filter(Boolean)
    const entryName = parts.length > 1 ? parts.slice(1).join('/') : file.name
    if (!entryName) continue

    const nameBytes = encoder.encode(entryName)
    const rawBytes = new Uint8Array(await file.arrayBuffer())
    const checksum = crc32(rawBytes)
    const { method, data } = await deflateRaw(rawBytes)

    // Local file header (30 bytes + filename)
    const localHeader = new Uint8Array(30 + nameBytes.length)
    const lv = new DataView(localHeader.buffer)
    lv.setUint32(0, 0x04034b50, true)
    lv.setUint16(4, 20, true) // version needed
    lv.setUint16(6, 0x0800, true) // UTF-8 filename flag
    lv.setUint16(8, method, true)
    lv.setUint16(10, 0, true) // mod time
    lv.setUint16(12, 0, true) // mod date
    lv.setUint32(14, checksum, true)
    lv.setUint32(18, data.length, true)
    lv.setUint32(22, rawBytes.length, true)
    lv.setUint16(26, nameBytes.length, true)
    lv.setUint16(28, 0, true) // extra len
    localHeader.set(nameBytes, 30)

    localChunks.push(localHeader, data)

    // Central directory header (46 bytes + filename)
    const centralHeader = new Uint8Array(46 + nameBytes.length)
    const cv = new DataView(centralHeader.buffer)
    cv.setUint32(0, 0x02014b50, true)
    cv.setUint16(4, 20, true)
    cv.setUint16(6, 20, true)
    cv.setUint16(8, 0x0800, true)
    cv.setUint16(10, method, true)
    cv.setUint16(12, 0, true)
    cv.setUint16(14, 0, true)
    cv.setUint32(16, checksum, true)
    cv.setUint32(20, data.length, true)
    cv.setUint32(24, rawBytes.length, true)
    cv.setUint16(28, nameBytes.length, true)
    cv.setUint16(30, 0, true)
    cv.setUint16(32, 0, true)
    cv.setUint16(34, 0, true)
    cv.setUint16(36, 0, true)
    cv.setUint32(38, 0, true)
    cv.setUint32(42, offset, true)
    centralHeader.set(nameBytes, 46)

    centralChunks.push(centralHeader)
    offset += localHeader.length + data.length
  }

  const centralSize = centralChunks.reduce((sum, chunk) => sum + chunk.length, 0)
  const eocd = new Uint8Array(22)
  const ev = new DataView(eocd.buffer)
  ev.setUint32(0, 0x06054b50, true)
  ev.setUint16(4, 0, true)
  ev.setUint16(6, 0, true)
  ev.setUint16(8, centralChunks.length, true)
  ev.setUint16(10, centralChunks.length, true)
  ev.setUint32(12, centralSize, true)
  ev.setUint32(16, offset, true)
  ev.setUint16(20, 0, true)

  const blob = new Blob([...localChunks, ...centralChunks, eocd], {
    type: 'application/zip',
  })
  const safeName = folderName.replace(/[^A-Za-z0-9_.-]/g, '_') || 'project'
  return new File([blob], `${safeName}.zip`, { type: 'application/zip' })
}
