import json, os
from typing import Dict, Any, List, Union

# ⚠️ ИМПОРТ ФУНКЦИЙ ДЛЯ РЕФЕРАЛЬНОЙ ПРОГРАММЫ
# Функции get_referrer_id и add_bonus_kilograms больше не нужны здесь,
# но оставим импорт, если они используются где-то еще в этом файле 
# или как заглушки, хотя их можно удалить после удаления логики бонусов.
# Для чистоты кода мы их уберем, так как они здесь больше не используются.
# from services.users import get_referrer_id, add_bonus_kilograms 

# -------------------------------------------------------------
# 1. ТАРИФНАЯ МАТРИЦА
# -------------------------------------------------------------

# Стандартный тариф (заглушка)
DEFAULT_TARIFF = 1.0 

# Тип данных для тарифов может содержать int или float (для цен за кг)
PricingTier = Dict[str, Union[int, float, str]]
PricingList = List[PricingTier]

# Цены для маршрута: Китай (Урумчи) -> Худжанд
URUMCHI_KHUJAND_PRICING: PricingList = [
    {"max_density": 100, "price_per_m3": 190, "type": "VOLUME"},
    {"max_density": 150, "price_per_m3": 200, "type": "VOLUME"},
    {"max_density": 220, "price_per_m3": 220, "type": "VOLUME"},
    {"max_density": 250, "price_per_kg": 1.00, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 300, "price_per_kg": 0.90, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 350, "price_per_kg": 0.85, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 450, "price_per_kg": 0.80, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 550, "price_per_kg": 0.75, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 650, "price_per_kg": 0.70, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 850, "price_per_kg": 0.65, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 950, "price_per_kg": 0.60, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 9999, "price_per_kg": 0.55, "type": "WEIGHT_OVER_DENSITY"},
]

# Цены для маршрута: Китай (Иу) -> Худжанд
YIWU_KHUJAND_PRICING: PricingList = [
    {"max_density": 100, "price_per_m3": 220, "type": "VOLUME"},
    {"max_density": 150, "price_per_m3": 230, "type": "VOLUME"},
    {"max_density": 220, "price_per_m3": 250, "type": "VOLUME"},
    {"max_density": 250, "price_per_kg": 1.13, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 300, "price_per_kg": 1.03, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 350, "price_per_kg": 0.98, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 450, "price_per_kg": 0.93, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 550, "price_per_kg": 0.88, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 650, "price_per_kg": 0.83, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 850, "price_per_kg": 0.78, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 950, "price_per_kg": 0.73, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 9999, "price_per_kg": 0.68, "type": "WEIGHT_OVER_DENSITY"},
]

# Цены для маршрута: Китай (Урумчи) -> Душанбе
URUMCHI_DUSHANBE_PRICING: PricingList = [
    {"max_density": 100, "price_per_m3": 195, "type": "VOLUME"},
    {"max_density": 150, "price_per_m3": 205, "type": "VOLUME"},
    {"max_density": 220, "price_per_m3": 225, "type": "VOLUME"},
    {"max_density": 250, "price_per_kg": 1.05, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 300, "price_per_kg": 0.95, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 350, "price_per_kg": 0.90, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 450, "price_per_kg": 0.85, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 550, "price_per_kg": 0.80, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 650, "price_per_kg": 0.75, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 850, "price_per_kg": 0.70, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 950, "price_per_kg": 0.65, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 9999, "price_per_kg": 0.60, "type": "WEIGHT_OVER_DENSITY"},
]

# Цены для маршрута: Китай (Иу) -> Душанбе
YIWU_DUSHANBE_PRICING: PricingList = [
    {"max_density": 100, "price_per_m3": 225, "type": "VOLUME"},
    {"max_density": 150, "price_per_m3": 235, "type": "VOLUME"},
    {"max_density": 220, "price_per_m3": 255, "type": "VOLUME"},
    {"max_density": 250, "price_per_kg": 1.18, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 300, "price_per_kg": 1.08, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 350, "price_per_kg": 1.03, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 450, "price_per_kg": 0.98, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 550, "price_per_kg": 0.93, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 650, "price_per_kg": 0.88, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 850, "price_per_kg": 0.83, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 950, "price_per_kg": 0.78, "type": "WEIGHT_OVER_DENSITY"},
    {"max_density": 9999, "price_per_kg": 0.73, "type": "WEIGHT_OVER_DENSITY"},
]

# Цены для маршрута: Казахстан (Шымкент) -> Худжанд
KAZAKHSTAN_KHUJAND_PRICING: PricingList = [
    {"max_density": 220, "price_per_m3": 85, "type": "VOLUME"},
    {"max_density": 9999, "price_per_kg": 0.45, "type": "WEIGHT_OVER_DENSITY"},
]

# Цены для маршрута: Казахстан (Шымкент) -> Душанбе
KAZAKHSTAN_DUSHANBE_PRICING: PricingList = [
    {"max_density": 220, "price_per_m3": 95, "type": "VOLUME"},
    {"max_density": 9999, "price_per_kg": 0.55, "type": "WEIGHT_OVER_DENSITY"},
]

# Цены для маршрута: Узбекистан (Ташкент) -> Худжанд
UZBEKISTAN_KHUJAND_PRICING: PricingList = [
    {"max_density": 220, "price_per_m3": 55, "type": "VOLUME"},
    {"max_density": 9999, "price_per_kg": 0.35, "type": "WEIGHT_OVER_DENSITY"},
]

# Цены для маршрута: Узбекистан (Ташкент) -> Душанбе
UZBEKISTAN_DUSHANBE_PRICING: PricingList = [
    {"max_density": 220, "price_per_m3": 65, "type": "VOLUME"},
    {"max_density": 9999, "price_per_kg": 0.45, "type": "WEIGHT_OVER_DENSITY"},
]

# Сводная таблица для доступа по ключу маршрута
ROUTE_PRICING: Dict[str, Any] = {
    # ==========================================================
    # 🇷🇺 1. КЛЮЧИ ДЛЯ РУССКОГО ЯЗЫКА
    # ==========================================================
    
    # КИТАЙ (тип DENSITY)
    "🇨🇳 Китай (Урумчи) - 🇹🇯 Худжанд": {"type": "DENSITY", "tiers": URUMCHI_KHUJAND_PRICING},
    "🇨🇳 Китай (Иу) - 🇹🇯 Худжанд": {"type": "DENSITY", "tiers": YIWU_KHUJAND_PRICING},
    "🇨🇳 Китай (Урумчи) - 🇹🇯 Душанбе": {"type": "DENSITY", "tiers": URUMCHI_DUSHANBE_PRICING},
    "🇨🇳 Китай (Иу) - 🇹🇯 Душанбе": {"type": "DENSITY", "tiers": YIWU_DUSHANBE_PRICING},
    
    # КАЗАХСТАН / УЗБЕКИСТАН (тип DENSITY_WEIGHT)
    "🇰🇿 Казахстан (Шымкент) - 🇹🇯 Худжанд": {"type": "DENSITY_WEIGHT", "tiers": KAZAKHSTAN_KHUJAND_PRICING},
    "🇰🇿 Казахстан (Шымкент) - 🇹🇯 Душанбе": {"type": "DENSITY_WEIGHT", "tiers": KAZAKHSTAN_DUSHANBE_PRICING},
    "🇺🇿 Узбекистан (Ташкент) - 🇹🇯 Худжанд": {"type": "DENSITY_WEIGHT", "tiers": UZBEKISTAN_KHUJAND_PRICING},
    "🇺🇿 Узбекистан (Ташкент) - 🇹🇯 Душанбе": {"type": "DENSITY_WEIGHT", "tiers": UZBEKISTAN_DUSHANBE_PRICING},
    
    # ==========================================================
    # 🇹🇯 2. КЛЮЧИ ДЛЯ ТАДЖИКСКОГО ЯЗЫКА (КИРИЛЛИЦА)
    # ==========================================================
    
    # КИТАЙ (Хитой)
    "🇨🇳 Хитой (Иу) - 🇹🇯 Хуҷанд": {"type": "DENSITY", "tiers": YIWU_KHUJAND_PRICING},
    "🇨🇳 Хитой (Ӯрумчӣ) - 🇹🇯 Хуҷанд": {"type": "DENSITY", "tiers": URUMCHI_KHUJAND_PRICING},
    "🇨🇳 Хитой (Иу) - 🇹🇯 Душанбе": {"type": "DENSITY", "tiers": YIWU_DUSHANBE_PRICING},
    "🇨🇳 Хитой (Ӯрумчӣ) - 🇹🇯 Душанбе": {"type": "DENSITY", "tiers": URUMCHI_DUSHANBE_PRICING},

    # КАЗАХСТАН
    "🇰🇿 Қазоқистон (Шымкент) - 🇹🇯 Хуҷанд": {"type": "DENSITY_WEIGHT", "tiers": KAZAKHSTAN_KHUJAND_PRICING},
    "🇰🇿 Қазоқистон (Шымкент) - 🇹🇯 Душанбе": {"type": "DENSITY_WEIGHT", "tiers": KAZAKHSTAN_DUSHANBE_PRICING},
    
    # УЗБЕКИСТАН
    "🇺🇿 Ӯзбекистон (Тошкент) - 🇹🇯 Хуҷанд": {"type": "DENSITY_WEIGHT", "tiers": UZBEKISTAN_KHUJAND_PRICING},
    "🇺🇿 Ӯзбекистон (Тошкент) - 🇹🇯 Душанбе": {"type": "DENSITY_WEIGHT", "tiers": UZBEKISTAN_DUSHANBE_PRICING},


    # ==========================================================
    # 3. КЛЮЧИ ДЛЯ УЗБЕКСКОГО ЯЗЫКА (ЛАТИНИЦА)
    # ==========================================================
    
    # КИТАЙ (Xitoy) в ХУДЖАНД (Xo‘jand)
    "🇨🇳 Xitoy (Yiwu) - 🇹🇯 Xo‘jand": {"type": "DENSITY", "tiers": YIWU_KHUJAND_PRICING}, 
    "🇨🇳 Xitoy (Urumchi) - 🇹🇯 Xo‘jand": {"type": "DENSITY", "tiers": URUMCHI_KHUJAND_PRICING}, 
    
    # КИТАЙ (Xitoy) в ДУШАНБЕ (Dushanbe)
    "🇨🇳 Xitoy (Yiwu) - 🇹🇯 Dushanbe": {"type": "DENSITY", "tiers": YIWU_DUSHANBE_PRICING}, 
    "🇨🇳 Xitoy (Urumchi) - 🇹🇯 Dushanbe": {"type": "DENSITY", "tiers": URUMCHI_DUSHANBE_PRICING},

    # КАЗАХСТАН
    "🇰🇿 Qozog‘iston (Chimkent) - 🇹🇯 Xo‘jand": {"type": "DENSITY_WEIGHT", "tiers": KAZAKHSTAN_KHUJAND_PRICING},
    "🇰🇿 Qozog‘iston (Chimkent) - 🇹🇯 Dushanbe": {"type": "DENSITY_WEIGHT", "tiers": KAZAKHSTAN_DUSHANBE_PRICING},
    
    # УЗБЕКИСТАН
    "🇺🇿 O‘zbekiston (Toshkent) - 🇹🇯 Xo‘jand": {"type": "DENSITY_WEIGHT", "tiers": UZBEKISTAN_KHUJAND_PRICING}, 
    "🇺🇿 O‘zbekiston (Toshkent) - 🇹🇯 Dushanbe": {"type": "DENSITY_WEIGHT", "tiers": UZBEKISTAN_DUSHANBE_PRICING},
}


# -------------------------------------------------------------
# 2. ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# -------------------------------------------------------------

def calculate_total_volume(data: Dict[str, Any]) -> float:
    """Рассчитывает общий объем груза в кубометрах (m³)."""
    L = data.get('length', 0) / 100
    W = data.get('width', 0) / 100
    H = data.get('height', 0) / 100
    quantity = data.get('quantity', 0)
    total_volume = (L * W * H) * quantity
    return total_volume

def calculate_density(data: Dict[str, Any], total_volume: float) -> float:
    """Рассчитывает плотность груза в кг/м³."""
    weight_per_item = data.get('weight_per_item', 0)
    quantity = data.get('quantity', 0)
    total_weight = weight_per_item * quantity
    if total_volume <= 0:
        return 0 
    density = total_weight / total_volume
    return density


# -------------------------------------------------------------
# 3. ОСНОВНАЯ ФУНКЦИЯ РАСЧЕТА СТОИМОСТИ 
# -------------------------------------------------------------

async def calculate_price_full(user_id: int, route_from: str, route_to: str, cargo_data: Dict[str, Any]) -> float | None:
    
    # 1. Расчет объема, веса и плотности
    total_volume = calculate_total_volume(cargo_data)
    total_weight = cargo_data.get('weight_per_item', 0) * cargo_data.get('quantity', 0)

    if total_volume <= 0 or total_weight <= 0:
        return None 
        
    density = calculate_density(cargo_data, total_volume)
    
    # 2. Определение ключа маршрута и тарифов
    route_key = f"{route_from} - {route_to}"
    route_info = ROUTE_PRICING.get(route_key)

    if not route_info:
        print(f"WARNING: Тарифы для маршрута {route_key} не найдены в встроенной матрице.")
        return None 
        
    pricing_tiers = route_info.get("tiers")
    total_price = None

    # 3. ЛОГИКА РАСЧЕТА ПО ТИПУ МАРШРУТА
    
    if route_info["type"] == "DENSITY" or route_info["type"] == "DENSITY_WEIGHT":
        
        for tier in pricing_tiers:
            if density <= tier["max_density"]:
                
                # Расчет по Объему (цена за м³)
                if "price_per_m3" in tier:
                    price_per_m3 = tier["price_per_m3"]
                    total_price = total_volume * price_per_m3
                
                # Расчет по Весу (цена за кг)
                elif "price_per_kg" in tier:
                    price_per_kg = tier["price_per_kg"]
                    total_price = total_weight * price_per_kg

                break 
    
    # 4. Проверка итоговой цены (если тариф не найден или плотность слишком высока)
    if total_price is None:
        print(f"WARNING: Груз ({density:.2f} кг/м³) не соответствует ни одному тарифу.")
        return None
        
    # 5. 🎁 ЛОГИКА НАЧИСЛЕНИЯ РЕФЕРАЛЬНЫХ БОНУСОВ 🎁
    # УДАЛЕНО: Эта логика перенесена в отдельный обработчик, 
    # который срабатывает после подтверждения заказа менеджером.
    
    # 6. Возвращаем итоговую цену
    return round(total_price, 2)