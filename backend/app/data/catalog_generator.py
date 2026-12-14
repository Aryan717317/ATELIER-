"""Deterministic synthetic e-commerce catalog, user interactions, and search qrels generator."""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from app.models import Product, UserEvent, UserProfileSummary


CATEGORIES: dict[str, dict] = {
    "Audio & Acoustics": {
        "brands": ["Vesper Audio", "Braunberg", "Kanto Studio", "Monolith Lab"],
        "accent": "#D94E28",
        "archetypes": [
            ("Over-Ear ANC Headphones", "Headphones", "headphone", (180, 460), ["wireless", "anc", "noise-cancelling", "bluetooth", "travel", "hi-fi", "spatial"], "Closed-back planar wireless headphones with adaptive active noise cancellation, memory-foam acoustic seals, and 40-hour battery life for flights and focused studio work."),
            ("True Wireless Studio Earbuds", "Earbuds", "earbuds", (110, 260), ["wireless", "earbuds", "anc", "commute", "sweatproof", "compact", "usb-c"], "Pocket-sized active noise-cancelling in-ear monitors tuned for neutral vocal clarity, seamless multipoint pairing, and quiet daily commuting."),
            ("Desktop Headphone DAC & Amp", "Amplifiers", "dial", (140, 390), ["dac", "amplifier", "hi-fi", "balanced", "desktop", "analog", "lossless"], "Precision Class-A solid-state desktop digital-to-analog converter with stepped aluminum volume attenuator and low-noise balanced output."),
            ("Nearfield Bookshelf Speakers", "Speakers", "speaker", (240, 620), ["speakers", "studio", "hi-fi", "desktop", "wireless", "bookshelf", "acoustic"], "Bi-amplified acoustic reference monitors featuring woven Kevlar woofers, silk-dome tweeters, and optical plus Bluetooth aptX HD inputs."),
            ("Portable Acoustic Field Speaker", "Speakers", "cylinder", (95, 230), ["portable", "bluetooth", "waterproof", "travel", "outdoor", "speaker"], "360-degree omnidirectional portable speaker wrapped in acoustic knit textile with IP67 weather sealing and warm bass radiator."),
            ("Modular Acoustic Felt Panels", "Room Acoustics", "grid", (65, 175), ["acoustic", "studio", "soundproofing", "felt", "desk", "minimal"], "Compression-molded recycled PET acoustic wall tiles engineered to tame mid-high studio echo and desk call reverberation."),
        ],
    },
    "Desk & Workspace": {
        "brands": ["Tactile Works", "Braunberg", "Sora Atelier", "Monolith Lab"],
        "accent": "#234E44",
        "archetypes": [
            ("Low-Profile Mechanical Keyboard", "Keyboards", "keyboard", (135, 285), ["mechanical", "keyboard", "tactile", "wireless", "hot-swap", "ergonomic", "typing"], "Gasket-mounted 75% mechanical keyboard machined from bead-blasted aluminum with PBT double-shot keycaps and whisper-quiet tactile switches."),
            ("Ergonomic Sculpted Vertical Mouse", "Mice & Input", "mouse", (75, 165), ["ergonomic", "mouse", "wireless", "precision", "usb-c", "silent"], "Precision optical wireless mouse contoured at a neutral wrist angle with electromagnetic MagWheel scrolling and silent microswitches."),
            ("Asymmetric Monitor Light Bar", "Desk Lighting", "lamp", (85, 195), ["lighting", "monitor", "anti-glare", "usb-c", "warm", "eye-care", "desk"], "Zero-glare optical monitor task lamp casting high-CRI stepless warm-to-daylight illumination across the keyboard without screen reflection."),
            ("Architectural Desk Organizer Tray", "Organization", "tray", (42, 115), ["organizer", "valet", "minimal", "desk", "storage", "modular"], "Milled modular catchall tray system for pens, SD cards, earbuds, and everyday studio hardware with cork-lined base."),
            ("Merino Wool & Cork Desk Mat", "Surfaces", "mat", (48, 105), ["desk-mat", "wool", "cork", "minimal", "warm", "ergonomic"], "Large-format natural merino felt and Portuguese cork desk pad that anchors mechanical keyboards and dampens typing acoustics."),
            ("Articulated Aluminum Laptop Stand", "Stands", "stand", (68, 150), ["stand", "laptop", "ergonomic", "aluminum", "minimal", "portable"], "Precision-hinged anodized riser elevating notebooks to eye level for improved posture and passive thermal airflow."),
        ],
    },
    "Lighting & Atmosphere": {
        "brands": ["Lumenhaus", "Sora Atelier", "Nomad Form", "Braunberg"],
        "accent": "#C97A16",
        "archetypes": [
            ("Cantilever Architectural Task Lamp", "Desk Lamps", "lamp", (145, 340), ["lamp", "desk", "dimmable", "warm", "architectural", "led", "reading"], "Counterweighted articulated task lamp with 97 CRI warm-dimming LED array, glare-free diffuser, and tactile rotary dimmer."),
            ("Cordless Portable Ambient Lantern", "Ambient Lamps", "lantern", (85, 190), ["cordless", "ambient", "warm", "bedside", "rechargeable", "dimmable", "glow"], "Rechargeable mouth-blown opal glass ambient table lamp emitting a candlelight 2200K-2700K warm glow for bedside or patio."),
            ("Linear Sunset Horizon Floor Lamp", "Floor Lamps", "lamp", (190, 420), ["floor-lamp", "ambient", "warm", "living-room", "minimal", "indirect"], "Ultra-slim vertical indirect wall-washer that projects a soft sunset gradient across plaster and concrete surfaces."),
            ("Stoneware Essential Oil Diffuser", "Atmosphere", "cylinder", (70, 145), ["diffuser", "ceramic", "ultrasonic", "calm", "home", "minimal"], "Matte unglazed porcelain ultrasonic mist diffuser with whisper-quiet operation and natural timer modes."),
            ("Smart Circadian Bedside Wake Light", "Bedside", "dial", (110, 225), ["bedside", "circadian", "warm", "alarm", "sleep", "ambient"], "Screen-free sunrise simulation bedside light combining warm amber fade-in with gentle acoustic chime melodies."),
        ],
    },
    "Carry & Travel": {
        "brands": ["Nomad Form", "Kanto Studio", "Monolith Lab", "Tactile Works"],
        "accent": "#3B5998",
        "archetypes": [
            ("Weatherproof Commuter Backpack", "Backpacks", "bag", (155, 320), ["backpack", "commute", "waterproof", "laptop", "travel", "carry-on"], "22L structured technical commuter backpack crafted from ballistic Cordura with suspended 16-inch laptop vault and luggage pass-through."),
            ("Modular Tech Cable & Charger Pouch", "Organizers", "pouch", (45, 95), ["pouch", "organizer", "travel", "tech", "compact", "cables"], "Accordion-opening travel tech kit keeping GaN chargers, SSDs, adapters, and dongles neatly separated in carry-on bags."),
            ("Ultralight Weekender Cabin Duffel", "Travel Bags", "bag", (175, 360), ["duffel", "travel", "carry-on", "weekender", "lightweight", "waterproof"], "35L cabin-compliant minimalist weekender featuring wide clamshell access, hidden passport pocket, and detachable padded strap."),
            ("65W GaN Triple-Port Travel Charger", "Power", "plug", (49, 98), ["charger", "gan", "usb-c", "travel", "fast-charge", "compact"], "Palm-sized gallium nitride power adapter delivering 65W PD across dual USB-C and USB-A ports with foldable international prongs."),
            ("Magnetic MagSafe Travel Power Bank", "Power", "battery", (58, 120), ["power-bank", "wireless", "magnetic", "travel", "slim", "usb-c"], "10,000mAh machined aluminum magnetic battery pack with integrated kickstand and pass-through rapid charging."),
        ],
    },
    "Home Objects": {
        "brands": ["Sora Atelier", "Lumenhaus", "Nomad Form", "Vesper Audio"],
        "accent": "#8C4A32",
        "archetypes": [
            ("Precision Gooseneck Pour-Over Kettle", "Coffee & Tea", "kettle", (125, 245), ["kettle", "coffee", "pour-over", "temperature", "kitchen", "minimal"], "Variable-temperature electric gooseneck kettle with PID degree accuracy, built-in brew stopwatch, and balanced walnut handle."),
            ("Double-Wall Borosilicate Coffee Carafe", "Coffee & Tea", "carafe", (38, 82), ["coffee", "pour-over", "glass", "carafe", "brewing", "minimal"], "Hand-blown thermal borosilicate pour-over server and dripper set preserving brew clarity and heat without scorching."),
            ("Digital Espresso & Brew Scale", "Coffee & Tea", "scale", (65, 160), ["scale", "coffee", "espresso", "timer", "precision", "usb-c"], "0.1g resolution waterproof coffee scale with automatic flow-rate readout, hidden LED matrix, and USB-C rechargeable battery."),
            ("Brushed Steel Modular Bookends", "Living", "grid", (45, 98), ["books", "steel", "shelf", "minimal", "home", "architectural"], "Heavy-gauge powder-coated bent steel bookends engineered with silicone feet to anchor art monographs and vinyl sleeves."),
            ("Ceramic Table Planter & Drainage Dish", "Living", "cylinder", (35, 88), ["planter", "ceramic", "home", "botanical", "minimal", "matte"], "Wheel-thrown stoneware planter with integrated glazed saucer, breathable matte clay walls, and clean cylindrical silhouette."),
        ],
    },
    "Wearables & Time": {
        "brands": ["Braunberg", "Monolith Lab", "Tactile Works", "Sora Atelier"],
        "accent": "#4A4E69",
        "archetypes": [
            ("Bauhaus Titanium Field Watch", "Watches", "watch", (210, 490), ["watch", "titanium", "minimal", "sapphire", "analog", "waterproof"], "Grade-2 bead-blasted titanium analog field watch with sapphire crystal, Swiss quartz movement, and luminous index markers."),
            ("Minimalist Mechanical Chrono Watch", "Watches", "watch", (320, 680), ["watch", "mechanical", "chronograph", "sapphire", "leather", "precision"], "Automatic exhibition-back chronograph inspired by 1960s German industrial instruments with Italian vegetable-tanned strap."),
            ("Braided Fluoroelastomer Watch Strap", "Straps", "strap", (32, 74), ["strap", "watch", "waterproof", "sport", "minimal", "quick-release"], "Breathable compression-molded fluoroelastomer watch band with quick-release titanium spring bars."),
            ("Digital Desk Flip & Pomodoro Clock", "Clocks", "clock", (65, 145), ["clock", "desk", "pomodoro", "timer", "minimal", "e-ink"], "Glare-free high-contrast e-ink desk clock and tactile focus timer with silent vibration alert and 6-month battery life."),
            ("Biometric Ceramic Smart Ring", "Smart Wearables", "ring", (220, 380), ["smart-ring", "sleep", "fitness", "titanium", "minimal", "health"], "Ultra-light PVD-coated titanium and ceramic wellness ring tracking HRV, sleep stages, and recovery without a glowing screen."),
        ],
    },
}

COLORWAYS = ["Matte Obsidian", "Warm Alabaster", "Brushed Titanium", "Sage Slate", "Terracotta Clay", "Raw Anodized Silver"]
MATERIALS = ["Anodized Aluminum", "Bead-Blasted Titanium", "Ballistic Cordura", "Opal Glass & Brass", "Stoneware Ceramic", "Merino Felt & Walnut"]
EDITION_PREFIXES = ["Series 01", "Studio", "Pro", "Compact", "Reference", "Atelier", "MK II", "Essential"]


def generate_catalog(seed: int = 42, target_count: int = 240) -> list[Product]:
    rng = random.Random(seed)
    products: list[Product] = []
    idx = 1

    # Flatten archetypes and generate balanced variations to reach target_count
    all_specs = []
    for cat_name, cat_data in CATEGORIES.items():
        for arch in cat_data["archetypes"]:
            all_specs.append((cat_name, cat_data["brands"], cat_data["accent"], arch))

    while len(products) < target_count:
        for cat_name, brands, accent, (arch_name, subcat, motif, price_range, base_tags, base_desc) in all_specs:
            if len(products) >= target_count:
                break
            brand = rng.choice(brands)
            edition = rng.choice(EDITION_PREFIXES)
            colorway = rng.choice(COLORWAYS)
            material = rng.choice(MATERIALS)
            low_p, high_p = price_range
            # Price variation by edition tier
            tier_mult = 1.18 if edition in ("Pro", "Reference", "MK II") else (0.86 if edition in ("Compact", "Essential") else 1.0)
            price = round(rng.uniform(low_p, high_p) * tier_mult, 2)
            # Round cleanly to .00 or .50 or .95
            price = float(int(price)) + rng.choice([0.0, 0.0, 0.5, 0.95])

            rating = round(min(5.0, max(3.6, rng.gauss(4.48, 0.32))), 2)
            sales = int(max(8, rng.paretovariate(1.45) * 35))
            review_count = max(3, int(sales * rng.uniform(0.18, 0.45)))
            in_stock = rng.random() > 0.07
            created_days_ago = rng.randint(1, 365)

            extra_tags = list(dict.fromkeys(base_tags + [
                colorway.split()[0].lower(),
                material.split()[0].lower(),
                subcat.lower(),
                edition.lower().replace(" ", "-"),
            ]))

            title = f"{brand} {arch_name} — {edition}"
            if rng.random() < 0.45:
                title = f"{brand} {edition} {arch_name}"

            desc = (
                f"{base_desc} Finished in {colorway.lower()} using {material.lower()}. "
                f"Engineered by {brand} for daily reliability and tactile precision."
            )

            products.append(
                Product(
                    item_id=f"prod_{idx:03d}",
                    title=title,
                    brand=brand,
                    category=cat_name,
                    subcategory=subcat,
                    price=round(price, 2),
                    rating=rating,
                    review_count=review_count,
                    sales_count=sales,
                    in_stock=in_stock,
                    colorway=colorway,
                    material=material,
                    tags=extra_tags,
                    description=desc,
                    created_days_ago=created_days_ago,
                    visual_motif=motif,
                    accent_hex=accent,
                )
            )
            idx += 1

    return products


PERSONA_BLUEPRINTS = [
    {
        "persona": "Minimalist Audiophile",
        "description": "Prioritizes lossless desktop DACs, planar headphones, and studio acoustic treatment.",
        "categories": ["Audio & Acoustics", "Desk & Workspace"],
        "tags": ["hi-fi", "anc", "dac", "acoustic", "balanced", "studio"],
        "price_pref": "premium",
    },
    {
        "persona": "Desk & Keyboard Architect",
        "description": "Obsesses over tactile mechanical keyboards, monitor light bars, and modular desk trays.",
        "categories": ["Desk & Workspace", "Lighting & Atmosphere"],
        "tags": ["mechanical", "ergonomic", "desk", "tactile", "usb-c", "minimal"],
        "price_pref": "mid-high",
    },
    {
        "persona": "Mobile Creative & Traveler",
        "description": "Looks for lightweight carry-on packs, GaN power, and wireless travel earbuds.",
        "categories": ["Carry & Travel", "Audio & Acoustics", "Wearables & Time"],
        "tags": ["travel", "wireless", "compact", "gan", "waterproof", "commute"],
        "price_pref": "mid",
    },
    {
        "persona": "Architectural Home & Coffee Ritualist",
        "description": "Collects warm ambient lamps, pour-over coffee gear, and tactile stoneware objects.",
        "categories": ["Home Objects", "Lighting & Atmosphere"],
        "tags": ["coffee", "pour-over", "warm", "ambient", "ceramic", "cordless"],
        "price_pref": "mid",
    },
    {
        "persona": "Horology & Industrial Collector",
        "description": "Drawn to Bauhaus titanium watches, precision timers, and reference Braunberg pieces.",
        "categories": ["Wearables & Time", "Desk & Workspace", "Home Objects"],
        "tags": ["watch", "titanium", "precision", "sapphire", "clock", "analog"],
        "price_pref": "premium",
    },
    {
        "persona": "Practical Essentials Seeker",
        "description": "Focuses on high-rated, high-value everyday carry, chargers, and desk basics.",
        "categories": ["Carry & Travel", "Desk & Workspace", "Home Objects"],
        "tags": ["usb-c", "compact", "essential", "ergonomic", "organizer"],
        "price_pref": "value",
    },
]

DEMO_USER_NAMES = [
    "Elena Vance", "Marcus Chen", "Soren Lindqvist", "Maya Kapoor", "Julian Mercer", "Nadia Okafor",
]


def generate_users_and_interactions(
    products: list[Product],
    seed: int = 42,
    num_users: int = 60,
) -> tuple[list[UserProfileSummary], list[UserEvent]]:
    rng = random.Random(seed + 101)
    base_time = datetime(2026, 12, 1, 9, 0, 0, tzinfo=timezone.utc)

    users: list[UserProfileSummary] = []
    events: list[UserEvent] = []

    # Group products by category for quick persona sampling
    by_cat: dict[str, list[Product]] = {}
    for p in products:
        by_cat.setdefault(p.category, []).append(p)

    # First add 1 explicit cold-start demo user with zero history
    users.append(
        UserProfileSummary(
            user_id="user_cold_start",
            name="New Visitor (Cold Start)",
            persona="First-Time Guest",
            description="Zero prior clicks or purchases. Demonstrates popularity + diversity cold-start fallback and real-time session adaptation.",
            preferred_categories=[],
            price_affinity="unobserved",
            interaction_count=0,
            recent_events=[],
        )
    )

    for u_idx in range(1, num_users + 1):
        bp = PERSONA_BLUEPRINTS[(u_idx - 1) % len(PERSONA_BLUEPRINTS)]
        uid = f"user_{u_idx:03d}"
        name = DEMO_USER_NAMES[u_idx - 1] if u_idx <= len(DEMO_USER_NAMES) else f"Member #{u_idx:03d}"

        # Score each product's affinity for this user's persona (+ small user-specific jitter)
        scored_pool: list[tuple[float, Product]] = []
        for p in products:
            aff = 0.05
            if p.category in bp["categories"]:
                aff += 2.5 if p.category == bp["categories"][0] else 1.5
            tag_overlap = len(set(p.tags) & set(bp["tags"]))
            aff += tag_overlap * 0.9
            if bp["price_pref"] == "value" and p.price < 120:
                aff += 1.0
            elif bp["price_pref"] == "premium" and p.price >= 180:
                aff += 0.9
            aff *= rng.uniform(0.65, 1.35)
            scored_pool.append((aff, p))

        weights = [w for w, _ in scored_pool]
        pool_items = [p for _, p in scored_pool]

        n_sessions = rng.randint(24, 58)
        user_events: list[UserEvent] = []
        chosen_items = rng.choices(pool_items, weights=weights, k=n_sessions)

        # Deduplicate slightly while allowing repeat views/carts -> purchases
        t_cursor = base_time - timedelta(days=rng.randint(15, 60))
        seen_recent: list[Product] = []
        for step, item in enumerate(chosen_items):
            t_cursor += timedelta(hours=rng.randint(2, 36), minutes=rng.randint(0, 59))
            ev_type = rng.choices(
                ["view", "cart", "purchase", "search_click"],
                weights=[0.54, 0.20, 0.14, 0.12],
                k=1,
            )[0]
            user_events.append(
                UserEvent(
                    user_id=uid,
                    item_id=item.item_id,
                    event_type=ev_type,
                    timestamp=t_cursor.isoformat(),
                    query=item.subcategory.lower() if ev_type == "search_click" else None,
                )
            )
            seen_recent.append(item)
            # Create co-purchase bundles (helps collaborative filtering learn strong item-item signals)
            if ev_type == "purchase" and rng.random() < 0.45:
                companion_candidates = [
                    c for c in by_cat.get(item.category, products)
                    if c.item_id != item.item_id and c.subcategory != item.subcategory
                ]
                if companion_candidates:
                    comp = rng.choice(companion_candidates)
                    t_cursor += timedelta(minutes=rng.randint(4, 25))
                    user_events.append(
                        UserEvent(
                            user_id=uid,
                            item_id=comp.item_id,
                            event_type="purchase",
                            timestamp=t_cursor.isoformat(),
                            query=None,
                        )
                    )

        user_events.sort(key=lambda e: e.timestamp)
        events.extend(user_events)

        users.append(
            UserProfileSummary(
                user_id=uid,
                name=name,
                persona=bp["persona"],
                description=bp["description"],
                preferred_categories=bp["categories"],
                price_affinity=bp["price_pref"],
                interaction_count=len(user_events),
                recent_events=list(reversed(user_events[-12:])),
            )
        )

    return users, events


def build_search_benchmark_qrels(products: list[Product]) -> list[dict]:
    """
    Create 16 realistic search evaluation queries with graded relevance (2=highly relevant, 1=relevant).
    Includes exact-term queries, semantic/intent queries with synonym gaps, and typo queries.
    """
    specs = [
        {"query": "quiet headphones for airplane travel", "subcats": ["Headphones", "Earbuds"], "tags": ["anc", "travel", "wireless"]},
        {"query": "warm ambient bedside glow", "subcats": ["Ambient Lamps", "Bedside"], "tags": ["warm", "ambient", "bedside", "glow"]},
        {"query": "mechanical keyboard tactile typing", "subcats": ["Keyboards"], "tags": ["mechanical", "tactile", "keyboard"]},
        {"query": "pour over coffee brewing kit", "subcats": ["Coffee & Tea"], "tags": ["coffee", "pour-over", "carafe", "kettle"]},
        {"query": "minimalist titanium analog wristwatch", "subcats": ["Watches"], "tags": ["titanium", "watch", "analog", "sapphire"]},
        {"query": "waterproof commuter laptop bag", "subcats": ["Backpacks"], "tags": ["backpack", "waterproof", "laptop", "commute"]},
        {"query": "usb-c fast travel power adapter", "subcats": ["Power"], "tags": ["gan", "charger", "usb-c", "power-bank"]},
        {"query": "studio desktop amplifier for headphones", "subcats": ["Amplifiers", "Speakers"], "tags": ["dac", "amplifier", "hi-fi", "desktop"]},
        {"query": "anti glare monitor task light", "subcats": ["Desk Lighting", "Desk Lamps"], "tags": ["monitor", "anti-glare", "lighting", "desk"]},
        {"query": "soundproofing wall tiles for office", "subcats": ["Room Acoustics"], "tags": ["acoustic", "felt", "soundproofing"]},
        {"query": "ergonomic wrist mouse wireless", "subcats": ["Mice & Input"], "tags": ["ergonomic", "mouse", "wireless"]},
        {"query": "cork and wool desk pad", "subcats": ["Surfaces"], "tags": ["cork", "wool", "desk-mat"]},
        {"query": "ceramic home planter matte", "subcats": ["Living"], "tags": ["planter", "ceramic"]},
        {"query": "pomodoro e-ink focus timer", "subcats": ["Clocks"], "tags": ["pomodoro", "clock", "e-ink", "timer"]},
        {"query": "bluetooth outdoor portable speaker", "subcats": ["Speakers"], "tags": ["portable", "bluetooth", "waterproof", "outdoor"]},
        {"query": "headphnes noise cancelling", "subcats": ["Headphones", "Earbuds"], "tags": ["anc", "noise-cancelling"]},
    ]

    qrels = []
    for spec in specs:
        judgments: dict[str, int] = {}
        for p in products:
            subcat_match = p.subcategory in spec["subcats"]
            tag_hits = len(set(p.tags) & set(spec["tags"]))
            if subcat_match and tag_hits >= 2:
                judgments[p.item_id] = 2
            elif subcat_match or tag_hits >= 2:
                judgments[p.item_id] = 1
        if judgments:
            qrels.append({"query": spec["query"], "qrels": judgments})

    return qrels
