// Agregación anual de SINADER 2024 por instalación (id_vu).
// Entrada:  sinader-2024.geojson  (395 MB, registros mensuales, ~241K features)
// Salida:   sinader-2024-annual.geojson  (~9.097 features, una por instalación)
//
// Para cada id_vu:
//   - cantidad_toneladas = suma anual de los 12 meses
//   - meses_activos = array de meses con reporte
//   - mes_pico = mes con mayor emisión
//   - n_reportes = número de registros mensuales
//   - conserva: razon_social, nombre_establecimiento, rubro, region, provincia,
//               comuna, latitud, longitud, tratamiento_n1_name, LER_capitulo
//
// Streaming: lee el GeoJSON línea a línea con Oboe-like regex partial parse.
// Como Node no tiene Oboe builtin, usamos un parser manual por chunks que
// extrae features individuales con balanceo de llaves.

const fs = require('fs');
const path = require('path');

const inputPath = path.join(__dirname, '..', 'data', 'sinader-2024.geojson');
const outputPath = path.join(__dirname, '..', 'data', 'sinader-2024-annual.geojson');

console.log('Input:', inputPath);
console.log('Input size:', (fs.statSync(inputPath).size / 1024 / 1024).toFixed(2), 'MB');

// Campos a conservar (propiedades de la instalación, no mensuales)
const installFields = [
    'id_vu', 'razon_social', 'nombre_establecimiento', 'rubro',
    'region', 'provincia', 'comuna', 'latitud', 'longitud',
    'tratamiento_n1_name', 'LER_capitulo'
];

// Campos mensuales a agregar
const monthlyField = 'cantidad_toneladas';

function isValidCoord(lat, lon) {
    if (lat === null || lat === undefined || lon === null || lon === undefined) return false;
    const latNum = parseFloat(lat);
    const lonNum = parseFloat(lon);
    if (isNaN(latNum) || isNaN(lonNum)) return false;
    if (latNum < -56 || latNum > -17) return false;
    if (lonNum < -76 || lonNum > -66) return false;
    return true;
}

// Agregador por id_vu
const installations = new Map();
let totalFeaturesRead = 0;
let totalTonnageRead = 0;
let invalidCoordCount = 0;
let noIdVuCount = 0;

function processFeature(feature) {
    totalFeaturesRead++;
    const props = feature.properties || {};
    const idVu = props.id_vu;
    if (idVu === undefined || idVu === null) {
        noIdVuCount++;
        return;
    }
    const lat = props.latitud;
    const lon = props.longitud;
    if (!isValidCoord(lat, lon)) {
        invalidCoordCount++;
        return;
    }
    const tons = parseFloat(props[monthlyField]) || 0;
    totalTonnageRead += tons;
    const mes = props.mes ? parseInt(props.mes, 10) : null;

    let entry = installations.get(idVu);
    if (!entry) {
        entry = {
            id_vu: idVu,
            razon_social: props.razon_social || null,
            nombre_establecimiento: props.nombre_establecimiento || null,
            rubro: props.rubro || null,
            region: props.region || null,
            provincia: props.provincia || null,
            comuna: props.comuna || null,
            latitud: lat,
            longitud: lon,
            tratamiento_n1_name: props.tratamiento_n1_name || null,
            LER_capitulo: props.LER_capitulo || null,
            cantidad_toneladas: 0,
            meses_activos: [],
            mes_pico: null,
            n_reportes: 0,
            _toneladas_por_mes: {}
        };
        installations.set(idVu, entry);
    }
    entry.cantidad_toneladas += tons;
    entry.n_reportes += 1;
    if (mes !== null && mes >= 1 && mes <= 12) {
        if (!entry.meses_activos.includes(mes)) entry.meses_activos.push(mes);
        entry._toneladas_por_mes[mes] = (entry._toneladas_por_mes[mes] || 0) + tons;
    }
}

// Streaming parser: lee el archivo en chunks, extrae features individuales
// balanceando llaves dentro del array "features":[...].
const readStream = fs.createReadStream(inputPath, { encoding: 'utf8', highWaterMark: 1024 * 1024 });
let buffer = '';
let inFeatures = false;
let depth = 0;
let featureStart = -1;
let featuresProcessed = 0;

readStream.on('data', (chunk) => {
    buffer += chunk;
    let pos = 0;
    while (pos < buffer.length) {
        if (!inFeatures) {
            // Buscar el inicio del array "features"
            const idx = buffer.indexOf('"features"', pos);
            if (idx === -1) {
                // Descartar todo menos el final (por si "features" está partido)
                if (buffer.length > 100) buffer = buffer.slice(buffer.length - 100);
                return;
            }
            // Encontrar el '[' después de "features"
            const bracketIdx = buffer.indexOf('[', idx);
            if (bracketIdx === -1) {
                buffer = buffer.slice(idx);
                return;
            }
            inFeatures = true;
            pos = bracketIdx + 1;
            continue;
        }

        // Dentro del array features: buscar objetos { ... }
        const ch = buffer[pos];
        if (ch === '{') {
            if (depth === 0) featureStart = pos;
            depth++;
        } else if (ch === '}') {
            depth--;
            if (depth === 0 && featureStart !== -1) {
                const featureStr = buffer.slice(featureStart, pos + 1);
                try {
                    const feature = JSON.parse(featureStr);
                    processFeature(feature);
                    featuresProcessed++;
                    if (featuresProcessed % 25000 === 0) {
                        console.log(`  Procesadas ${featuresProcessed} features... (${installations.size} instalaciones únicas)`);
                    }
                } catch (e) {
                    // Ignore parse errors (malformed feature)
                }
                featureStart = -1;
            }
        } else if (ch === ']' && depth === 0) {
            // Fin del array features
            console.log('  Fin del array features detectado.');
            buffer = '';
            return;
        }
        pos++;
    }
    // Conservar el resto no procesado
    buffer = buffer.slice(pos);
});

readStream.on('end', () => {
    console.log('\n=== LECTURA COMPLETADA ===');
    console.log(`Features leídas: ${totalFeaturesRead}`);
    console.log(`Features procesadas: ${featuresProcessed}`);
    console.log(`Instalaciones únicas (id_vu): ${installations.size}`);
    console.log(`Sin id_vu (descartadas): ${noIdVuCount}`);
    console.log(`Coords inválidas (descartadas): ${invalidCoordCount}`);
    console.log(`Tonelaje total leído: ${totalTonnageRead.toFixed(2)} t`);

    // Finalizar mes_pico por instalación y limpiar campo auxiliar
    let totalAnnualTonnage = 0;
    for (const entry of installations.values()) {
        totalAnnualTonnage += entry.cantidad_toneladas;
        // mes_pico = mes con mayor tonelaje
        let maxTons = -1;
        let pico = null;
        for (const [mes, t] of Object.entries(entry._toneladas_por_mes)) {
            if (t > maxTons) { maxTons = t; pico = parseInt(mes, 10); }
        }
        entry.mes_pico = pico;
        entry.meses_activos.sort((a, b) => a - b);
        delete entry._toneladas_por_mes;
    }

    console.log(`Tonelaje anual agregado: ${totalAnnualTonnage.toFixed(2)} t`);
    const drift = Math.abs(totalAnnualTonnage - totalTonnageRead);
    if (drift > 1) {
        console.warn(`  ⚠ Diferencia de ${drift.toFixed(2)} t entre lectura y agregación (puede ser por coords inválidas descartadas)`);
    }

    // Estadísticas por rubro
    const rubroStats = {};
    for (const e of installations.values()) {
        if (e.rubro) rubroStats[e.rubro] = (rubroStats[e.rubro] || 0) + 1;
    }
    console.log('\n=== INSTALACIONES POR RUBRO ===');
    Object.entries(rubroStats).sort((a, b) => b[1] - a[1]).forEach(([k, v]) => console.log(`  ${k}: ${v}`));

    // Construir GeoJSON de salida
    const features = [];
    for (const entry of installations.values()) {
        const lat = parseFloat(entry.latitud);
        const lon = parseFloat(entry.longitud);
        const props = {};
        installFields.forEach(k => {
            if (entry[k] !== null && entry[k] !== undefined) props[k] = entry[k];
        });
        props.cantidad_toneladas = Math.round(entry.cantidad_toneladas * 1000) / 1000; // 3 decimales
        props.meses_activos = entry.meses_activos;
        props.mes_pico = entry.mes_pico;
        props.n_reportes = entry.n_reportes;
        features.push({
            type: 'Feature',
            geometry: { type: 'Point', coordinates: [lon, lat] },
            properties: props
        });
    }

    const geojson = { type: 'FeatureCollection', features };
    fs.writeFileSync(outputPath, JSON.stringify(geojson));
    console.log(`\n=== ESCRITURA COMPLETADA ===`);
    console.log(`Output: ${outputPath}`);
    console.log(`Features: ${features.length}`);
    console.log(`Size: ${(fs.statSync(outputPath).size / 1024 / 1024).toFixed(2)} MB`);
});

readStream.on('error', (err) => {
    console.error('Error leyendo archivo:', err.message);
    process.exit(1);
});
