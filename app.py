from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'dev_secret_change_me'
base_dir = os.path.abspath(os.path.dirname(__file__))
db_path = os.path.join(base_dir, 'library.db')
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    author = db.Column(db.String(200), nullable=False)
    copies_total = db.Column(db.Integer, default=1, nullable=False)
    copies_available = db.Column(db.Integer, default=1, nullable=False)
    borrowings = db.relationship('Borrowing', backref='book', lazy=True)


class Borrower(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    borrowings = db.relationship('Borrowing', backref='borrower', lazy=True)


class Borrowing(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('book.id'), nullable=False)
    borrower_id = db.Column(db.Integer, db.ForeignKey('borrower.id'), nullable=False)
    borrow_date = db.Column(db.DateTime, default=datetime.utcnow)
    return_date = db.Column(db.DateTime, nullable=True)


# Create database tables if they don't exist. Using app.app_context() is
# compatible with modern Flask versions (Flask 3.x) where
# `before_first_request` decorator was removed.
with app.app_context():
    db.create_all()


@app.route('/')
def index():
    books = Book.query.order_by(Book.title).all()
    return render_template('index.html', books=books)


@app.route('/books/add', methods=['GET', 'POST'])
def add_book():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        author = request.form.get('author', '').strip()
        copies = int(request.form.get('copies', '1') or 1)
        if not title or not author:
            flash('Title and author are required.', 'danger')
            return redirect(url_for('add_book'))
        book = Book(title=title, author=author, copies_total=copies, copies_available=copies)
        db.session.add(book)
        db.session.commit()
        flash('Book added.', 'success')
        return redirect(url_for('index'))
    return render_template('add_book.html')


@app.route('/book/<int:book_id>')
def book_detail(book_id):
    book = Book.query.get_or_404(book_id)
    borrowers = Borrower.query.order_by(Borrower.name).all()
    active_borrowings = Borrowing.query.filter_by(book_id=book.id, return_date=None).all()
    history = Borrowing.query.filter_by(book_id=book.id).order_by(Borrowing.borrow_date.desc()).all()
    return render_template('book_detail.html', book=book, borrowers=borrowers, active_borrowings=active_borrowings, history=history)


@app.route('/book/<int:book_id>/borrow', methods=['POST'])
def borrow(book_id):
    book = Book.query.get_or_404(book_id)
    if book.copies_available < 1:
        flash('No copies available to borrow.', 'warning')
        return redirect(url_for('book_detail', book_id=book.id))

    borrower_id = request.form.get('borrower_id')
    new_borrower_name = request.form.get('new_borrower', '').strip()

    if new_borrower_name:
        borrower = Borrower(name=new_borrower_name)
        db.session.add(borrower)
        db.session.commit()
    else:
        borrower = Borrower.query.get(borrower_id)
        if not borrower:
            flash('Please select or enter a borrower name.', 'danger')
            return redirect(url_for('book_detail', book_id=book.id))

    borrowing = Borrowing(book_id=book.id, borrower_id=borrower.id)
    book.copies_available -= 1
    db.session.add(borrowing)
    db.session.commit()
    flash(f'Book borrowed by {borrower.name}.', 'success')
    return redirect(url_for('book_detail', book_id=book.id))


@app.route('/borrow/<int:borrowing_id>/return', methods=['POST'])
def return_book(borrowing_id):
    borrowing = Borrowing.query.get_or_404(borrowing_id)
    if borrowing.return_date is not None:
        flash('This borrowing is already returned.', 'info')
        return redirect(url_for('book_detail', book_id=borrowing.book_id))
    borrowing.return_date = datetime.utcnow()
    borrowing.book.copies_available += 1
    db.session.commit()
    flash('Book returned. Thank you!', 'success')
    return redirect(url_for('book_detail', book_id=borrowing.book_id))


@app.route('/borrowers')
def borrowers():
    borrowers = Borrower.query.order_by(Borrower.name).all()
    return render_template('borrowers.html', borrowers=borrowers)


@app.route('/borrowers/add', methods=['GET', 'POST'])
def add_borrower():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        if not name:
            flash('Name is required.', 'danger')
            return redirect(url_for('add_borrower'))
        borrower = Borrower(name=name)
        db.session.add(borrower)
        db.session.commit()
        flash('Borrower added.', 'success')
        return redirect(url_for('borrowers'))
    return render_template('add_borrower.html')


if __name__ == '__main__':
    # Ensure database exists before starting and run development server.
    with app.app_context():
        db.create_all()
    app.run(debug=True)


