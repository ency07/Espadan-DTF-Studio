// Same messages as web/worker.js, but the engine is the Python installed on this computer.
const encoder = new TextEncoder();
const decoder = new TextDecoder();

function unpack(value, block) {
  if (Array.isArray(value)) return value.map(item => unpack(item, block));
  if (value && typeof value === 'object') {
    if (value.$bytes) return block.slice(value.$bytes[0], value.$bytes[0] + value.$bytes[1]);
    return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, unpack(item, block)]));
  }
  return value;
}

onmessage = async ({ data: { id, name, args, bytes } }) => {
  try {
    const head = encoder.encode(JSON.stringify({ name, args, data: bytes !== undefined }));
    const size = new Uint8Array(4);
    new DataView(size.buffer).setUint32(0, head.length);
    const response = await fetch('/api', {
      method: 'POST', headers: { 'X-Espadan': '1' },
      body: new Blob([size, head, bytes === undefined ? new Uint8Array() : bytes]),
    });
    if (!response.ok) throw new Error((await response.json()).error);
    const reply = new Uint8Array(await response.arrayBuffer());
    const length = new DataView(reply.buffer).getUint32(0);
    const { result } = JSON.parse(decoder.decode(reply.subarray(4, 4 + length)));
    postMessage({ id, result: unpack(result, reply.subarray(4 + length)) });
  } catch (error) {
    const gone = error instanceof TypeError;
    postMessage({ id, error: gone ? 'El motor dejó de responder. Cierra la ventana y ábrela de nuevo.' : error.message });
  }
};

postMessage({ type: 'ready' });
