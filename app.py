from flask import Flask, request, jsonify, render_template, redirect, url_for, session
from models import db, Organizer, NGO, FoodListing
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import math

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SECRET_KEY'] = 'your-secret-key-here'

db.init_app(app)


def haversine(lat1, lon1, lat2, lon2):
    R = 6371  # Earth radius in km
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat/2)**2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon/2)**2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    distance = R * c
    return round(distance, 2)


@app.route('/')
def home():
    return render_template('home.html')

with app.app_context():
    db.create_all()  


# ---------- ORGANIZER SIGNUP ----------
@app.route('/organizer/signup', methods=['GET', 'POST'])
def organizer_signup():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        phone = request.form.get('phone')

        existing = Organizer.query.filter_by(email=email).first()
        if existing:
            return "Email already registered", 400

        hashed_pw = generate_password_hash(password)
        new_organizer = Organizer(name=name, email=email, password=hashed_pw, phone=phone)
        db.session.add(new_organizer)
        db.session.commit()

        return redirect(url_for('organizer_login'))

    return render_template('organizer_signup.html')


# ---------- ORGANIZER LOGIN ----------
@app.route('/organizer/login', methods=['GET', 'POST'])
def organizer_login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        organizer = Organizer.query.filter_by(email=email).first()
        if organizer and check_password_hash(organizer.password, password):
            session['organizer_id'] = organizer.id
            return redirect(url_for('organizer_dashboard'))

        return "Invalid credentials", 401

    return render_template('organizer_login.html')


# ---------- NGO SIGNUP ----------
@app.route('/ngo/signup', methods=['GET', 'POST'])
def ngo_signup():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        phone = request.form.get('phone')
        latitude = request.form.get('latitude')
        longitude = request.form.get('longitude')

        existing = NGO.query.filter_by(email=email).first()
        if existing:
            return "Email already registered", 400

        hashed_pw = generate_password_hash(password)
        new_ngo = NGO(name=name, email=email, password=hashed_pw, phone=phone,
                       latitude=latitude, longitude=longitude)
        db.session.add(new_ngo)
        db.session.commit()

        return redirect(url_for('ngo_login'))

    return render_template('ngo_signup.html')


# ---------- NGO LOGIN ----------
@app.route('/ngo/login', methods=['GET', 'POST'])
def ngo_login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        ngo = NGO.query.filter_by(email=email).first()
        if ngo and check_password_hash(ngo.password, password):
            session['ngo_id'] = ngo.id
            return redirect(url_for('ngo_dashboard'))

        return "Invalid credentials", 401

    return render_template('ngo_login.html')


# ---------- Dashboard placeholders  ----------
@app.route('/organizer/dashboard')
def organizer_dashboard():
    if 'organizer_id' not in session:
        return redirect(url_for('organizer_login'))
    listings = FoodListing.query.filter_by(organizer_id=session['organizer_id']).all()
    return render_template('organizer_dashboard.html', listings=listings)


@app.route('/ngo/dashboard')
def ngo_dashboard():
    if 'ngo_id' not in session:
        return redirect(url_for('ngo_login'))

    ngo = NGO.query.get(session['ngo_id'])
    all_listings = FoodListing.query.filter_by(status='pending').all()

    nearby_listings = []
    for listing in all_listings:
        distance = haversine(ngo.latitude, ngo.longitude, listing.latitude, listing.longitude)
        if distance <= 15:  # temp radius for testing
            nearby_listings.append({
                'listing': listing,
                'distance': distance
            })

    nearby_listings.sort(key=lambda x: x['distance'])

    return render_template('ngo_dashboard.html', nearby_listings=nearby_listings)

# ---------- POST SURPLUS FOOD (Organizer) ----------
@app.route('/food/post', methods=['GET', 'POST'])
def food_post():
    if 'organizer_id' not in session:
        return redirect(url_for('organizer_login'))

    if request.method == 'POST':
        food_type = request.form.get('food_type')
        quantity = request.form.get('quantity')
        pickup_location = request.form.get('pickup_location')
        latitude = request.form.get('latitude')
        longitude = request.form.get('longitude')
        expiry_time_str = request.form.get('expiry_time')

        expiry_time = datetime.strptime(expiry_time_str, '%Y-%m-%dT%H:%M')

        new_listing = FoodListing(
            organizer_id=session['organizer_id'],
            food_type=food_type,
            quantity=quantity,
            pickup_location=pickup_location,
            latitude=float(latitude),
            longitude=float(longitude),
            expiry_time=expiry_time,
            status='pending'
        )
        db.session.add(new_listing)
        db.session.commit()

        return redirect(url_for('organizer_dashboard'))

    return render_template('food_post.html')
@app.route('/food/accept/<int:listing_id>')
def accept_food(listing_id):
    if 'ngo_id' not in session:
        return redirect(url_for('ngo_login'))

    listing = FoodListing.query.get(listing_id)
    if listing and listing.status == 'pending':
        listing.status = 'accepted'
        listing.accepted_by_ngo_id = session['ngo_id']
        db.session.commit()

    return redirect(url_for('ngo_dashboard'))
if __name__ == '__main__':
    app.run(debug=True)
