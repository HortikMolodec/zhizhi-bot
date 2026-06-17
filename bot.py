import sqlite3
import asyncio
import logging
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

# ===== ТВОИ ДАННЫЕ =====
from config import BOT_TOKEN, ADMIN_ID
# =======================

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)
DATABASE_PATH = "zhizhi.db"

# === КНОПКИ ДЛЯ АДМИНА ===
admin_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="➕ Добавить марку")],
        [KeyboardButton(text="🍎 Добавить вкус")],
        [KeyboardButton(text="📋 Список товаров")],
        [KeyboardButton(text="👤 Выйти в меню пользователя")]
    ],
    resize_keyboard=True
)

# === КНОПКИ ДЛЯ ПОКУПАТЕЛЯ ===
user_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="📋 Меню")],
        [KeyboardButton(text="🛒 Корзина")],
        [KeyboardButton(text="🗑️ Очистить корзину")],
        [KeyboardButton(text="✅ Оформить заказ")]
    ],
    resize_keyboard=True
)

# === КНОПКИ РАЙОНОВ ===
district_menu = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="🏢 Речица", callback_data="district_recica")],
    [InlineKeyboardButton(text="🌅 Восток", callback_data="district_vostok")],
    [InlineKeyboardButton(text="🏙️ Центр", callback_data="district_center")]
])

# === ИНИЦИАЛИЗАЦИЯ БД ===
def init_database():
    with sqlite3.connect(DATABASE_PATH) as conn:
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS brands (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS flavors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                brand_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                price REAL NOT NULL,
                stock INTEGER DEFAULT 0,
                FOREIGN KEY (brand_id) REFERENCES brands (id) ON DELETE CASCADE
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS cart (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                flavor_id INTEGER NOT NULL,
                flavor_name TEXT,
                quantity INTEGER DEFAULT 1,
                price REAL NOT NULL
            )
        ''')
        
        conn.commit()
        logger.info("База данных готова")


# === FSM СОСТОЯНИЯ ===
class AddBrandStates(StatesGroup):
    waiting_for_name = State()

class AddFlavorStates(StatesGroup):
    waiting_for_brand = State()
    waiting_for_name = State()
    waiting_for_price = State()
    waiting_for_stock = State()

class CartStates(StatesGroup):
    waiting_for_quantity = State()


# === КОМАНДЫ ===
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    if message.from_user.id == ADMIN_ID:
        await message.answer(
            "👋 Привет, хозяин!\nВот админ-панель:",
            reply_markup=admin_menu
        )
    else:
        await message.answer(
            "👋 Добро пожаловать в магазин жиж!\n\n"
            "Выбирай что хочешь:",
            reply_markup=user_menu
        )


# === МЕНЮ ПОКУПАТЕЛЯ ===
@dp.message(F.text == "📋 Меню")
async def menu_button(message: types.Message):
    await show_menu(message)


@dp.message(F.text == "🛒 Корзина")
async def cart_button(message: types.Message):
    await show_cart(message)


@dp.message(F.text == "🗑️ Очистить корзину")
async def clear_cart_button(message: types.Message):
    await clear_cart(message)


@dp.message(F.text == "✅ Оформить заказ")
async def checkout_button(message: types.Message):
    await checkout(message)


# === ПОКАЗАТЬ МЕНЮ ===
async def show_menu(message: types.Message):
    with sqlite3.connect(DATABASE_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT id, name FROM brands ORDER BY name")
        brands = cursor.fetchall()
        
        if not brands:
            await message.answer("❌ Нет марок")
            return
        
        for brand in brands:
            cursor.execute("SELECT * FROM flavors WHERE brand_id = ?", (brand['id'],))
            flavors = cursor.fetchall()
            
            if flavors:
                text = f"🏷️ *{brand['name']}*\n\n"
                keyboard = InlineKeyboardMarkup(inline_keyboard=[])
                
                for f in flavors:
                    text += f"🍎 {f['name']}\n"
                    text += f"💰 {f['price']} BYN\n"
                    text += f"📦 В наличии: {f['stock']}\n\n"
                    keyboard.inline_keyboard.append([
                        InlineKeyboardButton(
                            text=f"➕ {f['name']} в корзину", 
                            callback_data=f"add_{f['id']}"
                        )
                    ])
                
                keyboard.inline_keyboard.append([
                    InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")
                ])
                
                await message.answer(text, parse_mode="Markdown", reply_markup=keyboard)


# === ДОБАВЛЕНИЕ В КОРЗИНУ ЧЕРЕЗ КНОПКУ ===
@dp.callback_query(lambda c: c.data and c.data.startswith("add_"))
async def add_to_cart_callback(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id == ADMIN_ID:
        await callback.answer("Хозяин, ты в админке!")
        return
    
    try:
        flavor_id = int(callback.data.split("_")[1])
        
        with sqlite3.connect(DATABASE_PATH) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM flavors WHERE id = ?", (flavor_id,))
            flavor = cursor.fetchone()
            
            if not flavor:
                await callback.answer("❌ Нет такого вкуса")
                return
            
            if flavor['stock'] <= 0:
                await callback.answer("❌ Нет в наличии")
                return
            
            await state.update_data(
                flavor_id=flavor['id'],
                flavor_name=flavor['name'],
                flavor_price=flavor['price']
            )
            
            await callback.message.answer(
                f"🍎 *{flavor['name']}*\n"
                f"💰 Цена: {flavor['price']} BYN\n\n"
                f"Сколько штук? (введи число)",
                parse_mode="Markdown"
            )
            await state.set_state(CartStates.waiting_for_quantity)
            await callback.answer()
            
    except Exception as e:
        logger.error(f"Ошибка: {e}")
        await callback.answer("⚠️ Ошибка")


@dp.message(CartStates.waiting_for_quantity, F.text.func(lambda x: x.isdigit()))
async def process_cart_quantity(message: types.Message, state: FSMContext):
    quantity = int(message.text)
    if quantity <= 0:
        await message.answer("❌ Нормально пиши")
        return
    
    data = await state.get_data()
    
    with sqlite3.connect(DATABASE_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO cart (user_id, flavor_id, flavor_name, quantity, price)
            VALUES (?, ?, ?, ?, ?)
        """, (message.from_user.id, data['flavor_id'], data['flavor_name'], quantity, data['flavor_price']))
        conn.commit()
    
    await message.answer(
        f"✅ {quantity} шт. *{data['flavor_name']}* добавлено в корзину!\n\n"
        f"Что дальше?\n"
        f"🛒 /cart - посмотреть корзину\n"
        f"📋 /menu - продолжить выбор",
        parse_mode="Markdown",
        reply_markup=user_menu
    )
    await state.clear()


@dp.message(CartStates.waiting_for_quantity)
async def invalid_quantity(message: types.Message):
    await message.answer("❌ Введи число, братан")


# === КОРЗИНА ===
async def show_cart(message: types.Message):
    if message.from_user.id == ADMIN_ID:
        await message.answer("Хозяин, ты в админке")
        return
    
    with sqlite3.connect(DATABASE_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM cart WHERE user_id = ?", (message.from_user.id,))
        cart = cursor.fetchall()
        
        if not cart:
            await message.answer("🛒 Корзина пуста", reply_markup=user_menu)
            return
        
        total = 0
        text = "🛒 *Твоя корзина:*\n\n"
        for item in cart:
            text += f"• {item['flavor_name']} x{item['quantity']} = {item['price'] * item['quantity']} BYN\n"
            total += item['price'] * item['quantity']
        
        text += f"\n💰 *Итого: {total} BYN*"
        
        await message.answer(text, parse_mode="Markdown", reply_markup=user_menu)


# === ОЧИСТКА КОРЗИНЫ ===
async def clear_cart(message: types.Message):
    if message.from_user.id == ADMIN_ID:
        await message.answer("Хозяин, ты в админке")
        return
    
    with sqlite3.connect(DATABASE_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM cart WHERE user_id = ?", (message.from_user.id,))
        conn.commit()
    
    await message.answer("🗑️ Корзина очищена", reply_markup=user_menu)


# === ОФОРМЛЕНИЕ ЗАКАЗА ===
async def checkout(message: types.Message):
    if message.from_user.id == ADMIN_ID:
        await message.answer("Хозяин, ты в админке")
        return
    
    with sqlite3.connect(DATABASE_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM cart WHERE user_id = ?", (message.from_user.id,))
        cart = cursor.fetchall()
        
        if not cart:
            await message.answer("🛒 Корзина пуста, нехуй оформлять", reply_markup=user_menu)
            return
        
        cart_items = []
        total = 0
        for item in cart:
            cart_items.append(f"{item['flavor_name']} x{item['quantity']}")
            total += item['price'] * item['quantity']
        
        await state.update_data(cart_items=cart_items, total=total)
        
        await message.answer(
            "🚚 *Выбери район доставки:*\n\n"
            "📍 Речица - доставка\n"
            "📍 Восток - доставка\n"
            "📍 Центр - доставка\n\n"
            "💰 Доставка бесплатная!",
            reply_markup=district_menu,
            parse_mode="Markdown"
        )


# === ВЫБОР РАЙОНА ===
@dp.callback_query(lambda c: c.data.startswith("district_"))
async def process_district(callback: types.CallbackQuery, state: FSMContext):
    district = callback.data.split("_")[1]
    data = await state.get_data()
    cart_items = data.get('cart_items', [])
    total = data.get('total', 0)
    
    # Очищаем корзину в БД
    with sqlite3.connect(DATABASE_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM cart WHERE user_id = ?", (callback.from_user.id,))
        conn.commit()
    
    # Формируем сообщение
    items_text = ", ".join(cart_items)
    message_text = f"Привет! Я хочу у вас купить {items_text}. Время и место согласуем ниже."
    
    # Отправляем сообщение в нужный чат
    if district == "recica":
        await bot.send_message("@HortikMolodec", message_text)
        await callback.message.answer(
            f"✅ Заказ передан в *Речицу*!\n\nСкоро с вами свяжутся:\n👉 @HortikMolodec",
            parse_mode="Markdown",
            reply_markup=user_menu
        )
    elif district == "vostok":
        await bot.send_message("@grizz_delaet", message_text)
        await callback.message.answer(
            f"✅ Заказ передан в *Восток*!\n\nСкоро с вами свяжутся:\n👉 @grizz_delaet",
            parse_mode="Markdown",
            reply_markup=user_menu
        )
    elif district == "center":
        await bot.send_message("@grizz_delaet", message_text)
        await callback.message.answer(
            f"✅ Заказ передан в *Центр*!\n\nСкоро с вами свяжутся:\n👉 @grizz_delaet",
            parse_mode="Markdown",
            reply_markup=user_menu
        )
    
    await callback.answer()
    await state.clear()


@dp.callback_query(lambda c: c.data == "back_to_menu")
async def back_to_menu(callback: types.CallbackQuery):
    await callback.message.answer("📋 Главное меню:", reply_markup=user_menu)
    await callback.answer()


# === АДМИН-КОМАНДЫ ===
@dp.message(F.text == "➕ Добавить марку")
async def add_brand_start(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("🏷️ Введи название марки:")
    await state.set_state(AddBrandStates.waiting_for_name)


@dp.message(AddBrandStates.waiting_for_name)
async def add_brand_name(message: types.Message, state: FSMContext):
    brand_name = message.text
    
    with sqlite3.connect(DATABASE_PATH) as conn:
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO brands (name) VALUES (?)", (brand_name,))
            conn.commit()
            await message.answer(f"✅ Марка '{brand_name}' добавлена!", reply_markup=admin_menu)
        except sqlite3.IntegrityError:
            await message.answer(f"❌ Марка '{brand_name}' уже есть", reply_markup=admin_menu)
    
    await state.clear()


@dp.message(F.text == "🍎 Добавить вкус")
async def add_flavor_start(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    
    with sqlite3.connect(DATABASE_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM brands")
        brands = cursor.fetchall()
        
        if not brands:
            await message.answer("❌ Сначала добавь марку", reply_markup=admin_menu)
            return
        
        brands_list = [dict(b) for b in brands]
        await state.update_data(brands_list=brands_list)
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[])
        for b in brands:
            keyboard.inline_keyboard.append([
                InlineKeyboardButton(text=b['name'], callback_data=f"brand_{b['id']}")
            ])
        
        await message.answer("🏷️ Выбери марку:", reply_markup=keyboard)
        await state.set_state(AddFlavorStates.waiting_for_brand)


@dp.callback_query(AddFlavorStates.waiting_for_brand, lambda c: c.data and c.data.startswith("brand_"))
async def add_flavor_brand(callback: types.CallbackQuery, state: FSMContext):
    brand_id = int(callback.data.split("_")[1])
    data = await state.get_data()
    brands_list = data.get('brands_list', [])
    brand = next((b for b in brands_list if b['id'] == brand_id), None)
    
    if not brand:
        await callback.answer("❌ Марка не найдена")
        await state.clear()
        return
    
    await state.update_data(flavor_brand_id=brand_id, flavor_brand_name=brand['name'])
    await callback.message.answer("🍎 Введи название вкуса:")
    await state.set_state(AddFlavorStates.waiting_for_name)
    await callback.answer()


@dp.message(AddFlavorStates.waiting_for_name)
async def add_flavor_name(message: types.Message, state: FSMContext):
    await state.update_data(flavor_name=message.text)
    await message.answer("💰 Введи цену:")
    await state.set_state(AddFlavorStates.waiting_for_price)


@dp.message(AddFlavorStates.waiting_for_price)
async def add_flavor_price(message: types.Message, state: FSMContext):
    try:
        price = float(message.text.replace(',', '.'))
        await state.update_data(flavor_price=price)
        await message.answer("📦 Введи количество в наличии:")
        await state.set_state(AddFlavorStates.waiting_for_stock)
    except ValueError:
        await message.answer("❌ Введи число, блять")


@dp.message(AddFlavorStates.waiting_for_stock)
async def add_flavor_stock(message: types.Message, state: FSMContext):
    try:
        stock = int(message.text)
        data = await state.get_data()
        
        with sqlite3.connect(DATABASE_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO flavors (brand_id, name, price, stock)
                VALUES (?, ?, ?, ?)
            """, (data['flavor_brand_id'], data['flavor_name'], data['flavor_price'], stock))
            conn.commit()
        
        await message.answer(
            f"✅ Вкус добавлен!\n\n"
            f"🏷️ Марка: {data['flavor_brand_name']}\n"
            f"🍎 Название: {data['flavor_name']}\n"
            f"💰 Цена: {data['flavor_price']} BYN\n"
            f"📦 В наличии: {stock} шт.",
            reply_markup=admin_menu
        )
        await state.clear()
        
    except ValueError:
        await message.answer("❌ Введи число")


@dp.message(F.text == "📋 Список товаров")
async def admin_show_products(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    
    with sqlite3.connect(DATABASE_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT id, name FROM brands")
        brands = cursor.fetchall()
        
        if not brands:
            await message.answer("❌ Нет марок", reply_markup=admin_menu)
            return
        
        text = "📋 *Все жижи:*\n\n"
        for brand in brands:
            cursor.execute("SELECT * FROM flavors WHERE brand_id = ?", (brand['id'],))
            flavors = cursor.fetchall()
            
            if flavors:
                text += f"🏷️ *{brand['name']}*\n"
                for f in flavors:
                    text += f"  🍎 {f['name']} - {f['price']} BYN (в наличии: {f['stock']})\n"
            text += "\n"
        
        await message.answer(text, parse_mode="Markdown", reply_markup=admin_menu)


@dp.message(F.text == "👤 Выйти в меню пользователя")
async def switch_to_user(message: types.Message):
    if message.from_user.id == ADMIN_ID:
        await message.answer("👋 Переключился в режим пользователя:", reply_markup=user_menu)
    else:
        await message.answer("⛔ Ты не админ")


async def main():
    init_database()
    logger.info("Бот запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())