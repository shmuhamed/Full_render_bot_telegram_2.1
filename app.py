import os
import logging
import threading
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_admin import Admin
from flask_admin.contrib.sqla import ModelView
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import json
from dotenv import load_dotenv

# ВАШИ ДАННЫЕ - ЖЁСТКО ВШИТЫ В КОД
SECRET_KEY = 'suvtekin-secret-key-2024-muha-muhamed'
TELEGRAM_TOKEN = '8586126815:AAHAGyah7Oz-8mHzUcFvRcHV3Dsug3sPT4g'
TELEGRAM_ADMIN_ID = '6349730260'

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Создаем Flask приложение
app = Flask(__name__)
app.config['SECRET_KEY'] = SECRET_KEY

# Используем PostgreSQL на Render
database_url = os.getenv('DATABASE_URL')
if database_url and database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
else:
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///cars.db'

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Импортируем и инициализируем базу данных
from flask_sqlalchemy import SQLAlchemy
db = SQLAlchemy(app)

# Модели базы данных
class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    telegram_id = db.Column(db.String(50))
    role = db.Column(db.String(20), default='user')
    permissions = db.Column(db.Text, default='{}')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def get_permissions(self):
        return json.loads(self.permissions) if self.permissions else {}
    
    def set_permissions(self, perms):
        self.permissions = json.dumps(perms)
    
    def is_authenticated(self):
        return True
    
    def is_active(self):
        return True
    
    def is_anonymous(self):
        return False
    
    def get_id(self):
        return str(self.id)

class Car(db.Model):
    __tablename__ = 'cars'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    price_usd = db.Column(db.Float, nullable=False)
    price_category = db.Column(db.String(50))
    brand = db.Column(db.String(100))
    model = db.Column(db.String(100))
    year = db.Column(db.Integer)
    mileage_km = db.Column(db.Integer)
    fuel_type = db.Column(db.String(50))
    transmission = db.Column(db.String(50))
    color = db.Column(db.String(50))
    engine_capacity = db.Column(db.Float)
    photo_url = db.Column(db.String(500))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Order(db.Model):
    __tablename__ = 'orders'
    
    id = db.Column(db.Integer, primary_key=True)
    car_id = db.Column(db.Integer, db.ForeignKey('cars.id'))
    telegram_user_id = db.Column(db.String(50))
    telegram_username = db.Column(db.String(100))
    telegram_first_name = db.Column(db.String(100))
    telegram_last_name = db.Column(db.String(100))
    full_name = db.Column(db.String(200))
    phone = db.Column(db.String(50))
    email = db.Column(db.String(100))
    message = db.Column(db.Text)
    status = db.Column(db.String(20), default='new')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    car = db.relationship('Car', backref='orders')

class PriceCategory(db.Model):
    __tablename__ = 'price_categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    min_price_usd = db.Column(db.Float)
    max_price_usd = db.Column(db.Float)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# Инициализация базы данных
def init_database():
    with app.app_context():
        db.create_all()
        
        # Создаем админа
        if not User.query.filter_by(username='muha').first():
            admin_user = User(
                username='muha',
                password=generate_password_hash('muhamed'),
                role='admin'
            )
            db.session.add(admin_user)
            logger.info("✅ Создан пользователь admin: muha")
        
        # Создаем ценовые категории
        categories = [
            ('0-3000$', 0, 3000),
            ('3000-6000$', 3000, 6000),
            ('6000-10000$', 6000, 10000),
            ('10000-20000$', 10000, 20000),
            ('20000+$', 20000, 1000000)
        ]
        
        for name, min_p, max_p in categories:
            if not PriceCategory.query.filter_by(name=name).first():
                category = PriceCategory(
                    name=name,
                    min_price_usd=min_p,
                    max_price_usd=max_p,
                    is_active=True
                )
                db.session.add(category)
        
        # Добавляем примеры автомобилей
        if Car.query.count() == 0:
            sample_cars = [
                {
                    'title': 'Toyota Camry 2020',
                    'description': 'Отличное состояние, полная комплектация',
                    'price_usd': 25000,
                    'price_category': '20000+$',
                    'brand': 'Toyota',
                    'model': 'Camry',
                    'year': 2020,
                    'mileage_km': 45000,
                    'fuel_type': 'Бензин',
                    'transmission': 'Автомат',
                    'color': 'Черный',
                    'engine_capacity': 2.5,
                    'photo_url': 'https://images.unsplash.com/photo-1621007947382-bb3c3994e3fb'
                },
                {
                    'title': 'Honda Civic 2018',
                    'description': 'Экономичный и надежный автомобиль',
                    'price_usd': 18000,
                    'price_category': '10000-20000$',
                    'brand': 'Honda',
                    'model': 'Civic',
                    'year': 2018,
                    'mileage_km': 60000,
                    'fuel_type': 'Бензин',
                    'transmission': 'Механика',
                    'color': 'Белый',
                    'engine_capacity': 1.8,
                    'photo_url': 'https://images.unsplash.com/photo-1593941707882-a5bba5338fe2'
                }
            ]
            
            for car_data in sample_cars:
                car = Car(**car_data)
                db.session.add(car)
        
        db.session.commit()
        logger.info("✅ База данных инициализирована")

# Настройка Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Кастомная ModelView для админки
class AdminModelView(ModelView):
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == 'admin'
    
    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for('login'))

class CarModelView(AdminModelView):
    column_list = ['id', 'title', 'price_usd', 'mileage_km', 'brand', 'year', 'is_active']
    column_labels = {
        'price_usd': 'Цена ($)',
        'mileage_km': 'Пробег (км)'
    }

class OrderModelView(AdminModelView):
    column_list = ['id', 'car', 'full_name', 'phone', 'status', 'created_at']

class UserModelView(AdminModelView):
    column_list = ['id', 'username', 'role', 'telegram_id', 'created_at']

class PriceCategoryModelView(AdminModelView):
    column_list = ['id', 'name', 'min_price_usd', 'max_price_usd', 'is_active']

# Создаем админ-панель
admin = Admin(app, name='Suvtekin Auto', template_mode='bootstrap3')
admin.add_view(CarModelView(Car, db.session, name='Автомобили'))
admin.add_view(OrderModelView(Order, db.session, name='Заказы'))
admin.add_view(PriceCategoryModelView(PriceCategory, db.session, name='Категории цен'))
admin.add_view(UserModelView(User, db.session, name='Пользователи'))

# Роуты
@app.route('/')
def index():
    return redirect(url_for('admin.index'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('admin.index'))
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('admin.index'))
        else:
            flash('Неверное имя пользователя или пароль', 'danger')
    
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Вход - Suvtekin Auto</title>
        <style>
            body { font-family: Arial; background: #f5f5f5; display: flex; justify-content: center; align-items: center; height: 100vh; }
            .login-box { background: white; padding: 40px; border-radius: 10px; box-shadow: 0 0 20px rgba(0,0,0,0.1); width: 100%; max-width: 400px; }
            input { width: 100%; padding: 12px; margin: 10px 0; border: 1px solid #ddd; border-radius: 5px; }
            button { background: #007bff; color: white; padding: 12px 20px; border: none; border-radius: 5px; width: 100%; cursor: pointer; }
        </style>
    </head>
    <body>
        <div class="login-box">
            <h2>🚗 Suvtekin Auto</h2>
            <p>Панель управления автосалоном</p>
            <form method="POST">
                <input type="text" name="username" placeholder="Логин" value="muha" required>
                <input type="password" name="password" placeholder="Пароль" value="muhamed" required>
                <button type="submit">Войти</button>
            </form>
            <p style="margin-top: 20px; color: #666; font-size: 14px;">Логин: muha, Пароль: muhamed</p>
        </div>
    </body>
    </html>
    '''

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# Telegram бот
def start_telegram_bot():
    """Запуск Telegram бота в отдельном потоке"""
    import asyncio
    from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
    from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
    
    async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        await update.message.reply_text(
            f'🚗 Привет, {user.first_name}!\n\n'
            f'Добро пожаловать в автосалон Suvtekin!\n\n'
            f'Доступные команды:\n'
            f'/start - Начало работы\n'
            f'/help - Помощь\n'
            f'/cars - Показать все автомобили\n'
            f'/categories - Показать по категориям цен'
        )
    
    async def show_cars(update: Update, context: ContextTypes.DEFAULT_TYPE):
        with app.app_context():
            cars = Car.query.filter_by(is_active=True).limit(5).all()
            
            if not cars:
                await update.message.reply_text("Автомобили не найдены.")
                return
            
            for car in cars:
                message = (
                    f"🚗 {car.title}\n\n"
                    f"📋 Описание: {car.description}\n"
                    f"💰 Цена: ${car.price_usd:,.0f}\n"
                    f"📏 Пробег: {car.mileage_km:,} км\n"
                    f"🏭 Марка: {car.brand}\n"
                    f"📅 Год: {car.year}\n"
                    f"⛽ Топливо: {car.fuel_type}\n"
                    f"⚙️ КПП: {car.transmission}\n"
                )
                
                keyboard = [[InlineKeyboardButton("📞 Заказать", callback_data=f"order_{car.id}")]]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await update.message.reply_text(message, reply_markup=reply_markup)
    
    async def show_categories(update: Update, context: ContextTypes.DEFAULT_TYPE):
        with app.app_context():
            categories = PriceCategory.query.filter_by(is_active=True).all()
            
            if not categories:
                await update.message.reply_text("Категории не настроены.")
                return
            
            message = "💰 Ценовые категории:\n\n"
            for cat in categories:
                count = Car.query.filter(
                    Car.price_usd >= cat.min_price_usd,
                    Car.price_usd <= cat.max_price_usd,
                    Car.is_active == True
                ).count()
                message += f"{cat.name}: {count} авто\n"
            
            await update.message.reply_text(message)
    
    async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        
        data = query.data
        
        if data.startswith('order_'):
            car_id = int(data.split('_')[1])
            
            with app.app_context():
                car = Car.query.get(car_id)
                if car:
                    # Сохраняем ID автомобиля для заказа
                    context.user_data['ordering_car'] = car_id
                    await query.message.reply_text(
                        f"📝 Заказ: {car.title}\n"
                        f"💰 Цена: ${car.price_usd:,.0f}\n\n"
                        f"Пожалуйста, введите ваше ФИО:"
                    )
    
    async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_data = context.user_data
        
        if 'ordering_car' in user_data and 'order_step' not in user_data:
            # Получаем ФИО
            user_data['full_name'] = update.message.text
            user_data['order_step'] = 'phone'
            await update.message.reply_text("📞 Теперь введите ваш номер телефона:")
        
        elif user_data.get('order_step') == 'phone':
            # Получаем телефон
            user_data['phone'] = update.message.text
            
            with app.app_context():
                car = Car.query.get(user_data['ordering_car'])
                if car:
                    # Создаем заказ
                    order = Order(
                        car_id=car.id,
                        telegram_user_id=str(update.effective_user.id),
                        telegram_username=update.effective_user.username,
                        telegram_first_name=update.effective_user.first_name,
                        telegram_last_name=update.effective_user.last_name,
                        full_name=user_data['full_name'],
                        phone=user_data['phone'],
                        status='new',
                        created_at=datetime.utcnow()
                    )
                    
                    db.session.add(order)
                    db.session.commit()
                    
                    # Очищаем данные
                    user_data.clear()
                    
                    await update.message.reply_text(
                        "✅ Заявка отправлена!\n\n"
                        "Менеджер свяжется с вами в ближайшее время."
                    )
                    
                    # Уведомляем админа
                    try:
                        from telegram.ext import Application as BotApp
                        admin_app = Application.builder().token(TELEGRAM_TOKEN).build()
                        await admin_app.bot.send_message(
                            chat_id=TELEGRAM_ADMIN_ID,
                            text=f"📥 Новый заказ #{order.id}\nАвто: {car.title}\nКлиент: {order.full_name}\nТел: {order.phone}"
                        )
                    except Exception as e:
                        logger.error(f"Ошибка уведомления админа: {e}")
    
    async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            '📋 Помощь по боту:\n\n'
            '/cars - Показать автомобили\n'
            '/categories - Ценовые категории\n'
            'Для заказа нажмите "Заказать" под авто'
        )
    
    # Создаем и запускаем бота
    try:
        application = Application.builder().token(TELEGRAM_TOKEN).build()
        
        application.add_handler(CommandHandler("start", start))
        application.add_handler(CommandHandler("help", help_command))
        application.add_handler(CommandHandler("cars", show_cars))
        application.add_handler(CommandHandler("categories", show_categories))
        application.add_handler(CallbackQueryHandler(button_callback))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
        
        logger.info("🤖 Telegram бот запускается...")
        application.run_polling(allowed_updates=Update.ALL_TYPES)
        
    except Exception as e:
        logger.error(f"❌ Ошибка бота: {e}")

# Запуск бота в отдельном потоке
def run_bot_in_background():
    """Запуск бота в фоновом режиме"""
    import time
    time.sleep(5)  # Ждем немного перед запуском
    
    try:
        start_telegram_bot()
    except Exception as e:
        logger.error(f"Бот упал с ошибкой: {e}")
        # Пытаемся перезапустить через 30 секунд
        time.sleep(30)
        run_bot_in_background()

# Инициализируем базу данных
init_database()

if __name__ == '__main__':
    # Запускаем бота в отдельном потоке
    import threading
    bot_thread = threading.Thread(target=run_bot_in_background, daemon=True)
    bot_thread.start()
    
    # Запускаем веб-приложение
    port = int(os.environ.get('PORT', 5000))
    logger.info(f"🚀 Запуск Suvtekin Auto на порту {port}")
    logger.info(f"🔗 Админка: http://localhost:{port}/admin")
    logger.info(f"🔑 Логин: muha, Пароль: muhamed")
    logger.info(f"🤖 Telegram бот токен: {TELEGRAM_TOKEN[:10]}...")
    app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)
