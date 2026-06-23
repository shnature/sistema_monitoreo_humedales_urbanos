const fs = require('fs');
const path = require('path');

const inputPath = path.join(__dirname, '..', 'data', 'sinader-2024.geojson');
const outputPath = path.join(__dirname, '..', 'data', 'sinader-2024-lite.geojson');

console.log('Reading GeoJSON...');
const raw = fs.readFileSync(inputPath, 'utf8');
const geojson = JSON.parse(raw);

console.log('Original features:', geojson.features.length);

// Keep only essential properties
const essentialKeys = [
    'id_vu', 'razon_social', 'nombre_establecimiento', 'rubro', 'region',
    'provincia', 'comuna', 'latitud', 'longitud', 'cantidad_toneladas',
    'tratamiento_n1_name', 'tratamiento_n2_name', 'tratamiento_n3_name',
    'LER_capitulo', 'LER_subcapitulo', 'año', 'mes'
];

const liteFeatures = geojson.features.map(f => {
    const props = {};
    essentialKeys.forEach(key => {
        if (f.properties[key] !== undefined && f.properties[key] !== null) {
            props[key] = f.properties[key];
        }
    });
    return {
        type: 'Feature',
        geometry: f.geometry,
        properties: props
    };
});

// Deduplicate by id_vu (keep first occurrence)
const seen = new Set();
const uniqueFeatures = liteFeatures.filter(f => {
    if (seen.has(f.properties.id_vu)) return false;
    seen.add(f.properties.id_vu);
    return true;
});

console.log('Unique establishments:', uniqueFeatures.length);

const liteGeojson = {
    type: 'FeatureCollection',
    features: uniqueFeatures
};

fs.writeFileSync(outputPath, JSON.stringify(liteGeojson));
console.log('Saved:', outputPath);
console.log('Size:', (fs.statSync(outputPath).size / 1024 / 1024).toFixed(2), 'MB');
