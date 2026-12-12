import data_guide from './data/guide.json' with { type: 'json' };
import data_festivals from './data/festivals.json' with { type: 'json' };
import data_stays from './data/stays.json' with { type: 'json' };
import data_destinations from './data/destinations.json' with { type: 'json' };
import data_districts from './data/districts.json' with { type: 'json' };
import data_attractions from './data/attractions.json' with { type: 'json' };
import data_local_food from './data/local_food.json' with { type: 'json' };
import data_restaurants from './data/restaurants.json' with { type: 'json' };
import data_restaurant_menus from './data/restaurant_menus.json' with { type: 'json' };
import data_registered_homestays from './data/registered_homestays.json' with { type: 'json' };
import data_food_catalogue_candidates from './data/food_catalogue_candidates.json' with { type: 'json' };
import data_accommodation_categories from './data/accommodation_categories.json' with { type: 'json' };
import data_destination_coverage from './data/destination_coverage.json' with { type: 'json' };
import data_coverage from './data/coverage.json' with { type: 'json' };
import data_destination_stays_mapping from './data/destination_stays_mapping.json' with { type: 'json' };
import data_destination_food_mapping from './data/destination_food_mapping.json' with { type: 'json' };
const datasets = {
  guide: data_guide, festivals: data_festivals,
  stays: data_stays, destinations: data_destinations, districts: data_districts,
  attractions: data_attractions, food: data_local_food, restaurants: data_restaurants,
  menus: data_restaurant_menus, homestays: data_registered_homestays,
  'food-candidates': data_food_catalogue_candidates, 'stay-categories': data_accommodation_categories,
  'destination-coverage': data_destination_coverage
};
const coverage = data_coverage;
const stayLinks = data_destination_stays_mapping;
const foodLinks = data_destination_food_mapping;
const normalize = value => String(value ?? '').trim().toLowerCase();
function matchDestination(value) {
  return datasets.destinations.find(d => [d.id, d.slug, d.name, ...d.aliases ?? []]
    .some(alias => normalize(alias) === normalize(value)));
}
function mapped(rows, links, destination, key) {
  const associations = new Map();
  for (const link of links) {
    if (link.destination_id === destination.id &&
        (!associations.has(link[key]) || link.relationship === 'direct_directory_association')) {
      associations.set(link[key], link.relationship);
    }
  }
  return rows.filter(row => associations.has(row.id))
    .map(row => ({ ...row, relationship: associations.get(row.id) }));
}
function positive(value, max) {
  const n = Number(value);
  return Number.isSafeInteger(n) && n >= 1 && n <= max ? n : null;
}
const unique = key => [...new Set(datasets.stays.map(row => row[key]).filter(Boolean))].sort();
const origin = process.env.FRONTEND_ORIGIN || 'http://localhost:3000';
export default function catalogue(req, res) {
  function send(status, body) {
    res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8',
      'Access-Control-Allow-Origin': origin, 'Access-Control-Allow-Methods': 'GET, OPTIONS' });
    res.end(JSON.stringify(body));
  }
  if (req.method === 'OPTIONS') return send(204);
  if (req.method !== 'GET') return send(405, { detail: 'Use GET' });
  let path, query;
  try {
    const url = new URL(req.url, 'http://localhost');
    path = url.pathname.replace(/\/$/, '').split('/').slice(1).map(decodeURIComponent);
    query = url.searchParams;
  } catch { return send(400, { detail: 'Invalid URL' }); }
  const [prefix, resource, id] = path;
  const missing = () => send(404, { detail: 'Resource not found' });
  if (!['api','travel-api'].includes(prefix) || path.length > 3) return missing();
  if (resource === 'health' && !id) return send(200, { status: 'ok' });
  if (resource === 'coverage' && !id) return send(200, coverage);
  if (!Object.hasOwn(datasets, resource)) return missing();
  if (resource === 'stays' && id === 'types') return send(200, unique('type'));
  if (resource === 'stays' && id === 'districts') return send(200, unique('district'));
  if (resource === 'stays' && id === 'destinations') return send(200, datasets.destinations);
  let rows = datasets[resource];
  if (id) {
    const row = resource === 'destinations' ? matchDestination(id)
      : rows.find(row => row.id === id || row.slug === id || row.destination_id === id);
    return row ? send(200, row) : missing();
  }
  const page = positive(query.get('page') ?? 1, Number.MAX_SAFE_INTEGER);
  const limit = positive(query.get('limit') ?? 24, 120);
  if (!page || !limit) return send(422, { detail: 'Use a positive integer page and a limit from 1 to 120' });
  if (query.get('destination')) {
    const dest = matchDestination(query.get('destination'));
    if (!dest) rows = [];
    else if (resource === 'stays') rows = mapped(rows, stayLinks, dest, 'stay_id');
    else if (resource === 'food') rows = mapped(rows, foodLinks, dest, 'food_id');
    else rows = rows.filter(row => row.destination_slug === dest.slug || row.destination_id === dest.id);
  }
  const search = normalize(query.get('search'));
  rows = rows.filter(row =>
    ['district', 'type', 'category', 'diet'].every(key =>
      !query.get(key) || normalize(row[key]) === normalize(query.get(key))) &&
    [row.name, row.locality, row.district, row.type, row.category, row.slug].some(v => normalize(v).includes(search)));
  if (resource === 'stays') {
    rows = rows.map(row => ({ relationship: null, ...row })).sort((a, b) =>
      Number(b.relationship === 'direct_directory_association') - Number(a.relationship === 'direct_directory_association') ||
      a.name.localeCompare(b.name));
  }
  send(200, { items: rows.slice((page - 1) * limit, page * limit), page, limit,
    total: rows.length, total_pages: Math.ceil(rows.length / limit) });
}

