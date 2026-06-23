const ExcelJS = require('exceljs');
const fs = require('fs');
const path = require('path');

const filePath = path.join(__dirname, '..', 'data', 'gi-sinader-2024-ckan.xlsx');
const outputPath = path.join(__dirname, '..', 'data', 'sinader-2024.geojson');
console.log('File size:', (fs.statSync(filePath).size / 1024 / 1024).toFixed(2), 'MB');

function isValidCoord(lat, lon) {
    if (lat === null || lon === null || lat === undefined || lon === undefined) return false;
    const latNum = parseFloat(lat);
    const lonNum = parseFloat(lon);
    if (isNaN(latNum) || isNaN(lonNum)) return false;
    if (latNum < -56 || latNum > -17) return false;
    if (lonNum < -76 || lonNum > -66) return false;
    return true;
}

const workbook = new ExcelJS.Workbook();
const ws = fs.createWriteStream(outputPath);
let invalidCount = 0;
let validCount = 0;
let headers = [];
let firstFeature = true;
const categoryStats = { regions: {}, rubros: {}, tratamientos: {}, comunas: {}, roles: {} };

ws.write('{"type":"FeatureCollection","features":[');

workbook.xlsx.readFile(filePath).then(() => {
    const sheet = workbook.worksheets[0];
    console.log('Sheet:', sheet.name, '| Rows:', sheet.rowCount);

    const headerRow = sheet.getRow(1);
    headerRow.eachCell((cell, colNumber) => {
        headers[colNumber] = cell.value;
    });

    sheet.eachRow((row, rowNumber) => {
        if (rowNumber === 1) return;

        const rowData = {};
        row.eachCell((cell, colNumber) => {
            const header = headers[colNumber];
            if (header) rowData[header] = cell.value;
        });

        const lat = rowData.latitud;
        const lon = rowData.longitud;

        if (!isValidCoord(lat, lon)) { invalidCount++; return; }

        const props = {};
        Object.keys(rowData).forEach(key => {
            if (rowData[key] !== null && rowData[key] !== undefined && rowData[key] !== '') {
                props[key] = rowData[key];
            }
        });

        // Stats
        if (props.region) categoryStats.regions[props.region] = (categoryStats.regions[props.region] || 0) + 1;
        if (props.rubro) categoryStats.rubros[props.rubro] = (categoryStats.rubros[props.rubro] || 0) + 1;
        if (props.tratamiento_n1_name) categoryStats.tratamientos[props.tratamiento_n1_name] = (categoryStats.tratamientos[props.tratamiento_n1_name] || 0) + 1;
        if (props.comuna) categoryStats.comunas[props.comuna] = (categoryStats.comunas[props.comuna] || 0) + 1;
        if (props.rol_establecimiento) categoryStats.roles[props.rol_establecimiento] = (categoryStats.roles[props.rol_establecimiento] || 0) + 1;

        const feature = JSON.stringify({
            type: 'Feature',
            geometry: { type: 'Point', coordinates: [parseFloat(lon), parseFloat(lat)] },
            properties: props
        });

        if (!firstFeature) ws.write(',');
        ws.write(feature);
        firstFeature = false;

        validCount++;
        if (validCount % 50000 === 0) console.log(`Processed ${validCount} valid rows...`);
    });

    ws.write(']}');
    ws.end();

    ws.on('finish', () => {
        console.log(`\n=== RESULTS ===`);
        console.log(`Valid: ${validCount} | Invalid: ${invalidCount}`);
        console.log(`Saved: ${outputPath}`);
        console.log(`Size: ${(fs.statSync(outputPath).size / 1024 / 1024).toFixed(2)} MB`);

        console.log('\n=== REGIONS ===');
        Object.entries(categoryStats.regions).sort((a, b) => b[1] - a[1]).forEach(([k, v]) => console.log(`  ${k}: ${v}`));

        console.log('\n=== RUBROS (Top 10) ===');
        Object.entries(categoryStats.rubros).sort((a, b) => b[1] - a[1]).slice(0, 10).forEach(([k, v]) => console.log(`  ${k}: ${v}`));

        console.log('\n=== TRATAMIENTO N1 ===');
        Object.entries(categoryStats.tratamientos).sort((a, b) => b[1] - a[1]).forEach(([k, v]) => console.log(`  ${k}: ${v}`));

        console.log('\n=== ROLES ===');
        Object.entries(categoryStats.roles).sort((a, b) => b[1] - a[1]).forEach(([k, v]) => console.log(`  ${k}: ${v}`));

        console.log('\n=== TOP 15 COMUNAS ===');
        Object.entries(categoryStats.comunas).sort((a, b) => b[1] - a[1]).slice(0, 15).forEach(([k, v]) => console.log(`  ${k}: ${v}`));

        // Save category stats for use in the map
        fs.writeFileSync(path.join(__dirname, '..', 'data', 'sinader-stats.json'), JSON.stringify(categoryStats, null, 2));
        console.log('\nStats saved to sinader-stats.json');
    });
}).catch(err => console.error('Error:', err.message));
