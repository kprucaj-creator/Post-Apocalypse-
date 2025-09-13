import random
import os
import pickle
import time
from datetime import timedelta, datetime
from colorama import Fore, Style, init
init(autoreset=True)

class Player:
    def __init__(self):
        self.health = 100
        self.hunger = 0
        self.thirst = 0
        self.fatigue = 0
        self.injuries = {}  # { 'wound': 20, 'fracture': 50 } - ключ: тип травмы, значение: длительность/степень
        self.sickness_level = 0
        self.inventory = {
            'суп': 0, 'котлета': 0, 'сухпай': 2, 'консервы': 1,
            'вода': 3, 'грязная вода': 0, 'лекарство': 0, 'бинт': 0, 'антисептик': 0,
            'нож': 1, 'топор': 0, 'зажигалка': 1, 'камень': 0, 'палки': 0, 'бревно': 0,
            'веревка': 0, 'ткань': 0, 'котелок': 1, 'рыба': 0, 'жареная рыба': 0,
            'самодельное копье': 0, 'самодельный топор': 0, 'фильтр для воды': 0,
            'металлолом': 0, 'железо': 0, 'уголь': 0, 'запчасти': 0, 'аккумулятор': 0,
            'грибы': 0, 'ягоды': 0, 'медицинские травы': 0, 'ловушка': 0,
            'карта': 0, 'бинокль': 0, 'аптечка': 0, 'фонарь': 0, 'батарейки': 0,
            'спальник': 0
        }
        # --- ИЗМЕНЕНИЕ ---
        # Словарь с прочностью по умолчанию для всех инструментов
        self.default_durability = {'нож': 100, 'топор': 100, 'самодельный топор': 50, 'самодельное копье': 30, 'ловушка': 20, 'фонарь': 100}
        self.tool_durability = {'нож': 100} # Начальная прочность только для ножа, остальное добавится при получении
        # --- КОНЕЦ ИЗМЕНЕНИЯ ---
        self.time = datetime(2025, 5, 1, 8, 0, 0)
        self.currentLocation = 'лес'
        self.bonfire_status = 'out' # 'out', 'smoldering', 'active'
        self.bonfireEndTime = None
        self.journal_entries_found = []
        self.bonfire_recipes = {'суп', 'жареная рыба', 'жареные грибы', 'травяной настой', 'очищенная вода'}
        self.shelter_level = 0
        self.shelter_inventory = {}
        self.companion = None
        self.companion_needs_last_check = self.time
        # --- ДОБАВЛЕНО ---
        self.companion_task = None # {'type': 'еда', 'end_time': datetime, 'found_items': []}
        # --- КОНЕЦ ДОБАВЛЕНИЯ ---
    def lose_health(self, amount):
        self.health = max(0, self.health - amount)
    def gain_health(self, amount):
        self.health = min(100, self.health + amount)
    def gain_fatigue(self, amount):
        self.fatigue = min(100, self.fatigue + amount)
    def lose_fatigue(self, amount):
        self.fatigue = max(0, self.fatigue - amount)
    # --- ИЗМЕНЕНИЕ ---
    def add_item(self, item, amount=1):
        if item in self.inventory:
            self.inventory[item] += amount
        else:
            self.inventory[item] = amount
        # Если предмет имеет прочность и его нет в списке прочности, добавляем его
        if item in self.default_durability and item not in self.tool_durability:
            self.tool_durability[item] = self.default_durability[item]
    # --- КОНЕЦ ИЗМЕНЕНИЯ ---
    def remove_item(self, item, amount=1):
        if item in self.inventory and self.inventory[item] >= amount:
            self.inventory[item] -= amount
            if self.inventory[item] == 0:
                del self.inventory[item]
            return True
        return False
    def check_stats(self):
        return self.health > 0
    def update_status_from_conditions(self):
        # Влияние болезней
        if self.sickness_level > 0:
            sickness_damage = self.sickness_level // 10
            self.lose_health(sickness_damage)
            Game.add_log(f"{Fore.RED}Вы чувствуете себя больным. Здоровье медленно падает.")
            # Шанс на самоизлечение болезни
            if random.random() < 0.02: # 2% шанс за тик времени
                self.sickness_level = max(0, self.sickness_level - random.randint(5, 15))
                Game.add_log(f"{Fore.GREEN}Вы чувствуете себя немного лучше. Болезнь отступает сама.")
        # Влияние травм
        for injury_type, duration in list(self.injuries.items()):
            damage_per_turn = 0
            if injury_type == 'рана':
                damage_per_turn = 1
                Game.add_log(f"{Fore.RED}Рана кровоточит. Вы теряете здоровье.")
                # Шанс на самозаживление раны
                if random.random() < 0.03: # 3% шанс за тик времени
                    self.injuries[injury_type] -= random.randint(5, 10) # Ускоряем заживление
                    Game.add_log(f"{Fore.GREEN}Ваша рана начинает затягиваться сама по себе.")
            elif injury_type == 'перелом':
                damage_per_turn = 2
                Game.add_log(f"{Fore.RED}Перелом сильно болит. Вы теряете здоровье.")
            self.lose_health(damage_per_turn)
            self.injuries[injury_type] -= 1
            if self.injuries[injury_type] <= 0:
                del self.injuries[injury_type]
                Game.add_log(f"{Fore.GREEN}{injury_type.capitalize()} зажила!")
    def pass_time(self, minutes):
        self.time += timedelta(minutes=minutes)
        self.hunger += minutes * 0.05
        self.thirst += minutes * 0.1
        self.fatigue += minutes * 0.07 # Усталость накапливается быстрее
        if self.hunger > 100: self.hunger = 100
        if self.thirst > 100: self.thirst = 100
        if self.fatigue > 100: self.fatigue = 100
        self.update_status_from_conditions()
        self.auto_drink()
        self.auto_eat()
        self.update_companion_needs(minutes)
        self.check_for_companion_request()
        # --- ДОБАВЛЕНО ---
        self.check_companion_task_completion() # Проверка завершения задания спутника
        # --- КОНЕЦ ДОБАВЛЕНИЯ ---
        if self.hunger >= 90:
            Game.add_log(f"{Fore.RED}Сильный голод. Это влияет на ваше здоровье.")
            self.lose_health(1)
        if self.thirst >= 90:
            Game.add_log(f"{Fore.RED}Сильная жажда. Это очень опасно.")
            self.lose_health(3)
        if self.fatigue >= 90:
            Game.add_log(f"{Fore.YELLOW}Вы чувствуете сильную усталость. Пора отдохнуть.")
        if self.bonfire_status == 'active' and self.time > self.bonfireEndTime:
            self.bonfire_status = 'smoldering'
            Game.add_log(f"{Fore.CYAN}Костер потух, но еще тлеет.")
        elif self.bonfire_status == 'smoldering' and self.time > self.bonfireEndTime + timedelta(hours=1):
            self.bonfire_status = 'out'
            Game.add_log(f"{Fore.CYAN}Костер полностью остыл.")
        self.check_for_random_event()
    def update_companion_needs(self, minutes):
        if self.companion and self.companion['location'] != 'shelter':
            self.companion['hunger'] = min(100, self.companion['hunger'] + minutes * 0.05 * 0.8)
            self.companion['thirst'] = min(100, self.companion['thirst'] + minutes * 0.1 * 0.8)
            self.companion['fatigue'] = min(100, self.companion['fatigue'] + minutes * 0.05 * 0.8)
            # Спутник сначала пытается есть и пить из своего инвентаря
            food_items = [item for item in self.companion['inventory'] if item in ['сухпай', 'консервы', 'жареная рыба', 'котлета', 'суп', 'ягоды', 'грибы']]
            drink_items = [item for item in self.companion['inventory'] if item in ['вода']]
            if self.companion['hunger'] >= 90 and len(food_items) > 0:
                food_choice = random.choice(food_items)
                self.remove_item_from_companion_inventory(food_choice)
                self.companion['hunger'] = max(0, self.companion['hunger'] - 30)
                Game.add_log(f"{Fore.CYAN}{self.companion['name']} съел {food_choice}. Его голод утолен.")
            elif self.companion['hunger'] >= 90 and self.inventory.get('сухпай', 0) > 0:
                self.remove_item('сухпай')
                self.companion['hunger'] = max(0, self.companion['hunger'] - 30)
                Game.add_log(f"{Fore.CYAN}{self.companion['name']} взял сухпай из вашего инвентаря. Его голод утолен.")
            if self.companion['thirst'] >= 90 and len(drink_items) > 0:
                drink_choice = random.choice(drink_items)
                self.remove_item_from_companion_inventory(drink_choice)
                self.companion['thirst'] = max(0, self.companion['thirst'] - 40)
                Game.add_log(f"{Fore.CYAN}{self.companion['name']} выпил воды. Его жажда утолена.")
            elif self.companion['thirst'] >= 90 and self.inventory.get('вода', 0) > 0:
                self.remove_item('вода')
                self.companion['thirst'] = max(0, self.companion['thirst'] - 40)
                Game.add_log(f"{Fore.CYAN}{self.companion['name']} выпил воды. Его жажда утолена.")
            if self.companion['fatigue'] >= 90:
                Game.add_log(f"{Fore.CYAN}{self.companion['name']} выглядит очень усталым. Ему нужно отдохнуть.")
    def check_for_companion_request(self):
        if not self.companion or self.companion['location'] == 'shelter':
            return
        time_since_last_check = self.time - self.companion_needs_last_check
        if time_since_last_check.total_seconds() < 3600: # Check once per hour
            return
        self.companion_needs_last_check = self.time
        # High hunger, thirst, or fatigue triggers a request
        if self.companion['hunger'] > 70 or self.companion['thirst'] > 70 or self.companion['fatigue'] > 70:
            request_type = None
            if self.companion['hunger'] > 70 and self.companion['hunger'] > self.companion['thirst'] and self.companion['hunger'] > self.companion['fatigue']:
                request_type = 'hunger'
            elif self.companion['thirst'] > 70 and self.companion['thirst'] > self.companion['hunger'] and self.companion['thirst'] > self.companion['fatigue']:
                request_type = 'thirst'
            elif self.companion['fatigue'] > 70:
                request_type = 'fatigue'
            if random.random() < self.companion['trust'] / 100:
                # Polite request for high trust
                if request_type == 'hunger':
                    Game.add_log(f"{Fore.CYAN}{self.companion['name']}: 'Слушай, приятель, у меня живот уже сводит. Не найдется чего-нибудь поесть?'")
                elif request_type == 'thirst':
                    Game.add_log(f"{Fore.CYAN}{self.companion['name']}: 'Можешь немного подождать? Я совсем высох, мне бы воды.'")
                elif request_type == 'fatigue':
                    Game.add_log(f"{Fore.CYAN}{self.companion['name']}: 'Я больше не могу. Может, устроим привал и немного поспим?'")
            else:
                # Demanding request for low trust
                if request_type == 'hunger':
                    Game.add_log(f"{Fore.RED}{self.companion['name']}: 'Эй! Почему ты не делишься? Я голоден.'")
                    self.companion['trust'] = max(0, self.companion['trust'] - 5)
                elif request_type == 'thirst':
                    Game.add_log(f"{Fore.RED}{self.companion['name']}: 'Ты что, не видишь, я еле иду? Мне нужна вода, и прямо сейчас.'")
                    self.companion['trust'] = max(0, self.companion['trust'] - 5)
                elif request_type == 'fatigue':
                    Game.add_log(f"{Fore.RED}{self.companion['name']}: 'Если ты думаешь, что я буду идти, пока не свалюсь, ты ошибаешься. Мне нужно отдохнуть.'")
                    self.companion['trust'] = max(0, self.companion['trust'] - 5)
            input(f"\nНажмите Enter, чтобы продолжить...")
    def add_item_to_companion_inventory(self, item, amount=1):
        if self.companion is None:
            Game.add_log(f"{Fore.RED}У вас нет спутника, чтобы передать ему предмет.")
            return
        if item in self.companion['inventory']:
            self.companion['inventory'][item] += amount
        else:
            self.companion['inventory'][item] = amount
    def remove_item_from_companion_inventory(self, item, amount=1):
        if self.companion is None:
            Game.add_log(f"{Fore.RED}У вас нет спутника, чтобы забрать у него предмет.")
            return
        if item in self.companion['inventory'] and self.companion['inventory'][item] >= amount:
            self.companion['inventory'][item] -= amount
            if self.companion['inventory'][item] == 0:
                del self.companion['inventory'][item]
            return True
        return False
    def auto_eat(self):
        # Автоматическое питание — использовать только безопасные продукты
        safe_food = ['суп', 'котлета', 'сухпай', 'консервы', 'жареная рыба', 'ягоды']
        food_items = [item for item in safe_food if self.inventory.get(item, 0) > 0]
        if self.hunger >= 90 and food_items:
            food_choice = random.choice(food_items)
            self.use_item(food_choice)
            Game.add_log(f"{Fore.GREEN}Вы почувствовали сильный голод и автоматически съели {food_choice}.")
    def auto_drink(self):
        # Автоматическое питье — только чистая вода (вода)
        drink_items = [item for item in ['вода'] if self.inventory.get(item, 0) > 0]
        if self.thirst >= 90 and drink_items:
            drink_choice = random.choice(drink_items)
            self.use_item(drink_choice)
            Game.add_log(f"{Fore.GREEN}Вы почувствовали сильную жажду и автоматически выпили {drink_choice}.")
    def use_item(self, item_name, amount=1): # Добавлен параметр amount
        if item_name not in self.inventory or self.inventory[item_name] == 0:
            Game.add_log(f"{Fore.RED}У вас нет этого предмета.")
            return
        item_effects = {
            'сухпай': {'hunger': 30},
            'консервы': {'hunger': 25},
            'вода': {'thirst': 40},
            'грязная вода': {'thirst': 25, 'sickness': 20},
            'суп': {'hunger': 40, 'thirst': 10},
            'котлета': {'hunger': 35},
            'жареная рыба': {'hunger': 25},
            'жареные грибы': {'hunger': 15, 'sickness': 5},
            'ягоды': {'hunger': 10, 'thirst': 5},
            'грибы': {'hunger': 10, 'sickness': 10},
            'бинт': {'heal_injury': 'рана'},
            'антисептик': {'heal_injury': 'рана', 'sickness': -10},
            'лекарство': {'sickness': -50},
            'травяной настой': {'sickness': -30},
            'аптечка': {'heal_injury': 'рана', 'sickness': -20, 'health': 20}
        }
        if item_name not in item_effects:
            Game.add_log(f"{Fore.YELLOW}Этот предмет нельзя использовать таким образом.")
            return
        # Проверка количества
        if self.inventory[item_name] < amount:
            Game.add_log(f"{Fore.RED}У вас недостаточно {item_name}.")
            return
        effects = item_effects[item_name]
        if self.remove_item(item_name, amount): # Удаляем указанное количество
            total_hunger_reduced = 0
            total_thirst_reduced = 0
            total_sickness_change = 0
            total_health_gained = 0
            injury_healed = None
            # Применяем эффекты для каждого использованного предмета
            for _ in range(amount):
                if 'hunger' in effects:
                    total_hunger_reduced += effects['hunger']
                if 'thirst' in effects:
                    total_thirst_reduced += effects['thirst']
                if 'sickness' in effects:
                    total_sickness_change += effects['sickness']
                if 'health' in effects:
                    total_health_gained += effects['health']
                if 'heal_injury' in effects:
                    injury_healed = effects['heal_injury'] # Предполагаем, что лечим одну травму
            # Обновляем статус игрока
            if total_hunger_reduced > 0:
                self.hunger = max(0, self.hunger - total_hunger_reduced)
                Game.add_log(f"{Fore.GREEN}Вы съели {amount} шт. {item_name}. Голод уменьшился на {total_hunger_reduced}.")
            if total_thirst_reduced > 0:
                self.thirst = max(0, self.thirst - total_thirst_reduced)
                Game.add_log(f"{Fore.GREEN}Вы выпили {amount} шт. {item_name}. Жажда утолена на {total_thirst_reduced}.")
            if total_health_gained > 0:
                self.health = min(100, self.health + total_health_gained)
                Game.add_log(f"{Fore.GREEN}Вы использовали {amount} шт. {item_name}. Здоровье увеличилось на {total_health_gained}.")
            if total_sickness_change != 0:
                self.sickness_level = max(0, self.sickness_level + total_sickness_change)
                Game.add_log(f"{Fore.CYAN}Использование {amount} шт. {item_name} повлияло на ваше самочувствие.")
            if injury_healed:
                 # Лечим травму, если она есть (один раз, независимо от количества предметов)
                if injury_healed in self.injuries:
                    del self.injuries[injury_healed]
                    Game.add_log(f"{Fore.GREEN}Вы успешно залечили {injury_healed}.")
                else:
                    Game.add_log(f"{Fore.YELLOW}У вас нет такой травмы.")
        self.pass_time(5 * amount) # Время проходит пропорционально количеству использованных предметов
    def use_item_menu(self):
        Game.game_instance.display_status()
        print(f"\n{Fore.YELLOW}{Style.BRIGHT}--- ИСПОЛЬЗОВАТЬ ПРЕДМЕТЫ ---")
        useable_items = [item for item in self.inventory if item in ['сухпай', 'консервы', 'вода', 'грязная вода', 'суп', 'котлета', 'жареная рыба', 'жареные грибы', 'ягоды', 'грибы', 'бинт', 'антисептик', 'лекарство', 'травяной настой', 'аптечка']]
        if not useable_items:
            print(f"{Fore.WHITE}У вас нет предметов, которые можно использовать.")
            return
        for item in useable_items:
            print(f"  - {item.capitalize()} ({self.inventory[item]} шт.)")
        item_choice = input(f"\nВведите название предмета, который хотите использовать, или 'отмена': ").lower()
        if item_choice == 'отмена':
            return
        if item_choice in self.inventory and self.inventory[item_choice] > 0:
            # Запрашиваем количество
            max_amount = self.inventory[item_choice]
            try:
                amount_str = input(f"Сколько штук {item_choice} использовать? (1-{max_amount}, по умолчанию 1): ").strip()
                if amount_str == "":
                    amount = 1
                else:
                    amount = int(amount_str)
                if 1 <= amount <= max_amount:
                     self.use_item(item_choice, amount)
                else:
                    Game.add_log(f"{Fore.RED}Неверное количество.")
            except ValueError:
                Game.add_log(f"{Fore.RED}Неверный ввод количества.")
        else:
            Game.add_log(f"{Fore.RED}Неверное название предмета или у вас его нет.")
    def show_inventory(self):
        print(f"\n{Fore.YELLOW}{Style.BRIGHT}--- ИНВЕНТАРЬ ---")
        # Создаем словарь только с предметами, количество которых больше нуля
        current_items = {item: count for item, count in self.inventory.items() if count > 0}
        if not current_items:
            print("Инвентарь пуст.")
        else:
            for item, count in current_items.items():
                durability_info = ""
                if item in self.tool_durability:
                    durability_info = f" ({self.tool_durability[item]}% прочности)"
                print(f"- {item.capitalize()}: {count} шт.{durability_info}")
    def read_journal(self):
        Game.game_instance.display_status()
        print(f"\n{Fore.YELLOW}{Style.BRIGHT}--- ЗАПИСИ ИЗ ДНЕВНИКА ---")
        if not self.journal_entries_found:
            print(f"{Fore.WHITE}У вас нет найденных записей.")
            input(f"\nНажмите Enter, чтобы продолжить...")
            return
        for i, entry in enumerate(self.journal_entries_found):
            print(f"{Fore.CYAN}--- Запись {i+1} ---")
            print(f"{Fore.WHITE}{entry}")
            print(f"{Fore.CYAN}-------------------")
        input(f"\nНажмите Enter, чтобы продолжить...")
    def check_for_random_event(self):
        if random.random() < 0.05:
            event_type = random.choice(['scream', 'find_eerie_object', 'strange_lights', 'animal_attack', 'friendly_encounter'])
            if event_type == 'scream':
                Game.add_log(f"{Fore.RED}Вдалеке раздался жуткий крик. Кажется, он не принадлежит человеку.")
            elif event_type == 'find_eerie_object':
                Game.add_log(f"{Fore.YELLOW}Среди мусора вы находите старую, обугленную игрушку. Она словно смотрит на вас...")
            elif event_type == 'strange_lights':
                Game.add_log(f"{Fore.CYAN}В ночном небе мелькают странные огни, двигаясь слишком быстро для самолета.")
            elif event_type == 'animal_attack':
                Game.add_log(f"{Fore.RED}Из кустов выпрыгивает дикое животное и нападает на вас!")
                self.lose_health(random.randint(5, 15))
            elif event_type == 'friendly_encounter':
                self.friendly_encounter()
    def friendly_encounter(self):
        # Встреча с выжившим: отдельное окно (очищаем экран) и цикл до явного выхода
        os.system('cls' if os.name == 'nt' else 'clear')
        survivor_type = random.choice(['торговец', 'охотник', 'одиночка', 'бывший солдат', 'инженер', 'медик'])
        # --- РАСШИРЕННЫЕ СПИСКИ ИМЁН ---
        male_names = [
            'Алекс', 'Миша', 'Глеб', 'Максим', 'Дэн', 'Костян', 'Руслан', 'Сергей', 'Иван', 'Пётр', 'Виктор',
            'Артём', 'Дмитрий', 'Николай', 'Андрей', 'Владимир', 'Олег', 'Юрий', 'Алексей', 'Борис',
            'Степан', 'Фёдор', 'Игорь', 'Кирилл', 'Егор', 'Виталий', 'Геннадий', 'Леонид', 'Вадим', 'Роман'
        ]
        female_names = [
            'Юля', 'Лена', 'Настя', 'Аня', 'Катя', 'Даша', 'Маша', 'Соня', 'Вероника', 'Марина', 'Кристина',
            'Света', 'Ольга', 'Татьяна', 'Елена', 'Ирина', 'Наталья', 'Мария', 'Дарья', 'Анастасия',
            'Валерия', 'Алёна', 'Полина', 'Ксения', 'Евгения', 'Анна', 'Виктория', 'Агата', 'Варвара', 'Злата'
        ]
        # --- КОНЕЦ РАСШИРЕННЫХ СПИСКОВ ---
        if random.random() < 0.5:
            survivor_name = random.choice(male_names)
            survivor_gender = 'male'
            gender_pronoun = 'он'
            gender_pronoun_acc = 'него' # винительный падеж
            gender_is = 'казался'
            gender_was = 'был'
            gender_looks = 'выглядит'
            gender_trusts = 'доверяет'
            gender_says = 'сказал'
            gender_thinks = 'думал'
            gender_himself = 'сам'
            gender_he = 'он'
        else:
            survivor_name = random.choice(female_names)
            survivor_gender = 'female'
            gender_pronoun = 'она'
            gender_pronoun_acc = 'нее' # винительный падеж
            gender_is = 'казалась'
            gender_was = 'была'
            gender_looks = 'выглядит'
            gender_trusts = 'доверяет'
            gender_says = 'сказала'
            gender_thinks = 'думала'
            gender_himself = 'сама'
            gender_he = 'она'
        # --- ДОБАВЛЕНО: Инициализация доверия при первой встрече ---
        survivor_trust = random.randint(20, 60) # Начальное доверие от 20 до 60
        # --- КОНЕЦ ДОБАВЛЕНИЯ ---
        Game.add_log(f"{Fore.GREEN}Вы встречаете другого выжившего! Е{'' if gender_pronoun == 'она' else 'го'} зовут {survivor_name}, и {gender_pronoun} {gender_is}, кажется, {survivor_type}.")
        if self.companion:
            # --- ИЗМЕНЕНО: Учитываем доверие и пол при встрече с напарником ---
            if survivor_trust > 50:
                Game.add_log(f"{Fore.YELLOW}{survivor_name} кивает вам и вашему спутнику. 'Привет, {self.companion['name']},' - {gender_says} {gender_pronoun}.")
            else:
                 Game.add_log(f"{Fore.YELLOW}{survivor_name} бросает быстрый взгляд на {self.companion['name']} и кивает вам.")
            # --- КОНЕЦ ИЗМЕНЕНИЯ ---
            self.pass_time(5)
            return
        # Цикл диалога — будет работать, пока игрок явно не выберет '4. Уйти'
        while True:
            os.system('cls' if os.name == 'nt' else 'clear')
            print(f"\n{Fore.CYAN}--- ВЗАИМОДЕЙСТВИЕ С {survivor_name.upper()} ({survivor_type}) ---")
            print(f"{Fore.WHITE}Вы видите человека в полуразрушенной куртке. {gender_pronoun.capitalize()} смотрит на вас настороженно.")
            print("1. Поговорить (узнать, что ему/ей нужно)")
            print("2. Предложить обмен")
            print("3. Попросить присоединиться")
            print("4. Уйти")
            choice = input("Ваш выбор: ").strip()
            if choice == '1':
                # --- РАСШИРЕННЫЕ ДИАЛОГИ ---
                # Основной пул диалогов
                dialogues = [
                    f"{survivor_name}: 'Привет. Давно не видела никого... Что ищешь в этих местах?'",
                    f"{survivor_name}: 'Будь осторожна в городе, там много мародеров. А в лесу — дикие звери.'",
                    f"{survivor_name}: 'Не знаю, что случилось. Просто однажды мир стал таким.'",
                    f"{survivor_name}: 'Я слышала, что где-то на севере есть безопасная зона. Но это, наверное, слухи.'",
                    f"{survivor_name}: 'У меня раньше была семья... Не знаю, где они сейчас. Надеюсь, живы.'",
                    f"{survivor_name}: 'Ты выглядишь неплохо. Наверное, умеешь выживать. Расскажи, как ты это делаешь?'",
                    f"{survivor_name}: 'Однажды я встретила группу выживших. Они были добры, но... потом их не стало. Я больше никому не доверяю полностью.'",
                    f"{survivor_name}: 'Иногда мне кажется, что это всё сон. Проснусь, и всё будет как прежде... Но это не сон.'",
                    f"{survivor_name}: 'У меня есть старая фотография. Я всегда ношу её с собой. Это напоминание о том, за что я борюсь.'",
                    f"{survivor_name}: 'Я нашла тут старую аптечку. Ничего особенного, но может кому-то пригодиться. Только не думай, что я отдам её просто так.'"
                ]
                # Диалоги, зависящие от типа выжившего
                if survivor_type == 'торговец':
                    dialogues.extend([
                        f"{survivor_name}: 'У меня есть кое-что интересное. За пару батончиков можно многое купить.'",
                        f"{survivor_name}: 'Торговля - это последнее, что удерживает нас от полного безумия. Люди всё ещё хотят обмениваться, значит, надежда есть.'"
                    ])
                elif survivor_type == 'охотник':
                    dialogues.extend([
                        f"{survivor_name}: 'Я ловлю кроликов и птиц. Это не так много, но помогает. Главное - знать, где искать.'",
                        f"{survivor_name}: 'В лесу есть места, где зверь водится. Я их знаю. Но я не поделюсь этой информацией просто так.'"
                    ])
                elif survivor_type == 'одиночка':
                    dialogues.extend([
                        f"{survivor_name}: 'Я привыкла быть одна. Компания - это риск. Но... приятно поговорить.'",
                        f"{survivor_name}: 'Одиночество - это цена выживания. Но иногда я чувствую себя... потерянной.'"
                    ])
                elif survivor_type == 'бывший солдат':
                     dialogues.extend([
                        f"{survivor_name}: 'Я видела много смертей. Это научило меня быть начеку. Надеюсь, ты не враг.'",
                        f"{survivor_name}: 'Дисциплина и порядок. Вот что раньше спасало. Теперь... порядка нет, но дисциплина осталась.'"
                    ])
                elif survivor_type == 'инженер':
                     dialogues.extend([
                        f"{survivor_name}: 'Я мог бы починить многое, если бы нашла нужные детали. Но всё разрушено.'",
                        f"{survivor_name}: 'Знания - это самое ценное, что у нас осталось. Они могут спасти мир... или уничтожить его снова.'"
                    ])
                elif survivor_type == 'медик':
                     dialogues.extend([
                        f"{survivor_name}: 'Я стараюсь помогать, когда могу. Но ресурсы... их почти не осталось.'",
                        f"{survivor_name}: 'Большинство ран можно залечить. Но душевные раны... они заживают гораздо медленнее.'"
                    ])

                # Выводим диалоги в окно встречи, а не в общий лог
                # Выбираем 2-3 случайных диалога
                num_dialogues = min(random.randint(2, 3), len(dialogues))
                selected_dialogues = random.sample(dialogues, num_dialogues)
                for line in selected_dialogues:
                    print(f"{Fore.YELLOW}{line}")
                    input("Нажмите Enter, чтобы продолжить...")
                # --- КОНЕЦ РАСШИРЕННЫХ ДИАЛОГОВ ---
            elif choice == '2':
                trade_wants = random.choice(['лекарство', 'зажигалка', 'ткань', 'бинт', 'рыба', 'вода', 'сухпай', 'антисептик', 'металлолом'])
                trade_gives = random.choice(['сухпай', 'консервы', 'вода', 'рыба', 'ткань', 'палки', 'камень', 'грязная вода'])
                trade_amount = random.randint(1, 3) # Уменьшено максимальное количество
                print(f"{Fore.YELLOW}{survivor_name} заинтересован{'' if gender_pronoun == 'она' else 'а'} в обмене. {gender_pronoun.capitalize()} хочет {trade_wants} и готов{'' if gender_pronoun == 'она' else 'а'} отдать {trade_amount} шт. {trade_gives}.")
                print(f"\n1. Обменять (требуется: {trade_wants})")
                print("2. Отмена")
                trade_choice = input("Ваш выбор: ").strip()
                if trade_choice == '1':
                    if self.remove_item(trade_wants):
                        self.add_item(trade_gives, trade_amount)
                        # --- ИЗМЕНЕНО: Вариативные реакции на успешный обмен ---
                        success_dialogues = [
                            f"{survivor_name}: 'Спасибо. Это как раз то, что нужно.'",
                            f"{survivor_name}: 'Отличная сделка. Надеюсь, это тебе пригодится.'",
                            f"{survivor_name}: 'Вот, держи. С тобой приятно иметь дело.'",
                            f"{survivor_name}: 'Обмен состоялся. До скорой встречи, надеюсь.'"
                        ]
                        print(f"{Fore.GREEN}Обмен прошёл успешно! Вы получили {trade_amount} шт. {trade_gives}.")
                        print(f"{Fore.YELLOW}{random.choice(success_dialogues)}")
                        # --- КОНЕЦ ИЗМЕНЕНИЯ ---
                        survivor_trust = min(100, survivor_trust + random.randint(2, 5)) # Повышаем доверие
                    else:
                        # --- ИЗМЕНЕНО: Вариативные реакции на неудачный обмен ---
                        fail_dialogues = [
                            f"{survivor_name}: 'У тебя этого нет. Ничего страшного.'",
                            f"{survivor_name}: 'Нет? Жаль. Может, в другой раз.'",
                            f"{survivor_name}: 'Ты шутишь? У тебя же нет этого.'",
                            f"{survivor_name}: 'Не пытайся меня обмануть. Я вижу, что у тебя пусто.'",
                            f"{survivor_name}: 'Хм. Похоже, ты не так богат{'' if gender_pronoun == 'она' else 'а'}, как думаешь.'"
                        ]
                        print(f"{Fore.RED}{random.choice(fail_dialogues)}")
                         # --- КОНЕЦ ИЗМЕНЕНИЯ ---
                         # Убрано: survivor_trust = max(0, survivor_trust - random.randint(1, 3)) # Снижаем доверие
                else:
                    print(f"{Fore.YELLOW}Обмен отменён.")
                    # --- ДОБАВЛЕНО: Реакция на отмену ---
                    cancel_dialogues = [
                        f"{survivor_name}: 'Ну ладно. Может, в другой раз.'",
                        f"{survivor_name}: 'Как хочешь. Я не настаиваю.'",
                        f"{survivor_name}: 'Понимаю. Удачи.'"
                    ]
                    print(f"{Fore.YELLOW}{random.choice(cancel_dialogues)}")
                    # --- КОНЕЦ ДОБАВЛЕНИЯ ---
                # --- ДОБАВЛЕНО ---
                input("Нажмите Enter, чтобы продолжить...")
                # --- КОНЕЦ ДОБАВЛЕНИЯ ---
                self.pass_time(5)
            elif choice == '3':
                print(f"{Fore.CYAN}Вы предлагаете {survivor_name} присоединиться к вам. {gender_pronoun.capitalize()} выглядит колеблющейся.")
                # --- ИЗМЕНЕНО: Учёт доверия и ресурсов ---
                # Базовый шанс присоединиться зависит от доверия
                base_chance = survivor_trust / 100.0
                # Повышение шанса за ресурсы
                resource_bonus = 0
                if self.inventory.get('сухпай', 0) >= 2:
                    resource_bonus += 0.2
                if self.inventory.get('вода', 0) >= 2:
                    resource_bonus += 0.15
                if self.inventory.get('бинт', 0) >= 1:
                    resource_bonus += 0.1
                # Итоговый шанс
                final_chance = min(0.95, base_chance + resource_bonus) # Максимум 95%

                # Проверка ресурсов для предложения
                has_resources = self.inventory.get('сухпай', 0) >= 2 and self.inventory.get('вода', 0) >= 1

                if has_resources:
                    print(f"{Fore.GREEN}1. Предложить припасы (2 сухпая, 1 воды)")
                    print("2. Отказаться от предложения")
                    recruit_choice = input("Ваш выбор: ").strip()
                    if recruit_choice == '1':
                        # --- ИЗМЕНЕНО: Используем расчётный шанс ---
                        if random.random() < final_chance:
                            self.remove_item('сухпай', 2)
                            self.remove_item('вода', 1)
                            # --- ИЗМЕНЕНО: Инициализация инвентаря спутника ---
                            companion_inventory = {}
                            # Спутник может иметь немного своих вещей
                            if random.random() < 0.5:
                                companion_inventory['рыба'] = random.randint(1, 2)
                            if random.random() < 0.3:
                                companion_inventory['палки'] = random.randint(2, 4)
                            if random.random() < 0.2 and survivor_type in ['охотник', 'бывший солдат']:
                                companion_inventory['самодельное копье'] = 1
                                companion_weapon = {'name': 'самодельное копье', 'durability': 50}
                            elif random.random() < 0.3 and survivor_type in ['торговец', 'инженер']:
                                 companion_inventory['нож'] = 1
                                 companion_weapon = {'name': 'нож', 'durability': 100}
                            else:
                                companion_weapon = {'name': None, 'durability': 0}
                            # --- КОНЕЦ ИЗМЕНЕНИЯ ---
                            self.companion = {
                                'name': survivor_name,
                                'type': survivor_type,
                                'location': 'follow',
                                'health': 100,
                                'hunger': 0,
                                'thirst': 0,
                                'fatigue': 0,
                                'inventory': companion_inventory, # Используем новый инвентарь
                                'trust': survivor_trust, # Используем накопленное доверие
                                'weapon': companion_weapon # Используем новое оружие
                            }
                            # --- ИЗМЕНЕНО: Вариативные реакции на согласие ---
                            success_recruit = [
                                f"{survivor_name}: 'Хорошо, я согласна. Надеюсь, мы сможем выжить вместе.'",
                                f"{survivor_name}: 'Ладно, пойдём. Но если ты меня подведёшь, я уйду.'",
                                f"{survivor_name}: 'Спасибо. Я с тобой. Давай держаться вместе.'",
                                f"{survivor_name}: 'Договорились. Надеюсь, ты хороший лидер.'"
                            ]
                            # Выбираем правильную фразу в зависимости от пола
                            if gender_pronoun == 'она':
                                success_msg = random.choice(success_recruit)
                            else:
                                # Заменяем женские окончания на мужские
                                male_success_recruit = [
                                    f"{survivor_name}: 'Хорошо, я согласен. Надеюсь, мы сможем выжить вместе.'",
                                    f"{survivor_name}: 'Ладно, пойдём. Но если ты меня подведёшь, я уйду.'",
                                    f"{survivor_name}: 'Спасибо. Я с тобой. Давай держаться вместе.'",
                                    f"{survivor_name}: 'Договорились. Надеюсь, ты хороший лидер.'"
                                ]
                                success_msg = random.choice(male_success_recruit)
                            print(f"{Fore.GREEN}{success_msg}")
                            print(f"{Fore.GREEN}{survivor_name} соглашается! {gender_pronoun.capitalize()} присоединяется к вашей команде.")
                            # --- КОНЕЦ ИЗМЕНЕНИЯ ---
                        else:
                            # --- ИЗМЕНЕНО: Вариативные реакции на отказ ---
                            fail_recruit = [
                                f"{survivor_name}: 'Спасибо за предложение, но я привыкла к одиночеству.'",
                                f"{survivor_name}: 'Нет. Я не могу доверять кому-то так быстро.'",
                                f"{survivor_name}: 'Ты выглядишь неплохо, но я пока не готова.'",
                                f"{survivor_name}: 'Мне жаль, но нет. Я должна идти своим путём.'",
                                f"{survivor_name}: 'Слишком большой риск. Я не могу.'"
                            ]
                            # Выбираем правильную фразу в зависимости от пола
                            if gender_pronoun == 'она':
                                fail_msg = random.choice(fail_recruit)
                            else:
                                # Заменяем женские окончания на мужские
                                male_fail_recruit = [
                                    f"{survivor_name}: 'Спасибо за предложение, но я привык к одиночеству.'",
                                    f"{survivor_name}: 'Нет. Я не могу доверять кому-то так быстро.'",
                                    f"{survivor_name}: 'Ты выглядишь неплохо, но я пока не готов.'",
                                    f"{survivor_name}: 'Мне жаль, но нет. Я должен идти своим путём.'",
                                    f"{survivor_name}: 'Слишком большой риск. Я не могу.'"
                                ]
                                fail_msg = random.choice(male_fail_recruit)
                            print(f"{Fore.RED}{fail_msg}")
                            # --- КОНЕЦ ИЗМЕНЕНИЯ ---
                    else:
                        print(f"{Fore.YELLOW}Вы решили, что не стоит тратить припасы.")
                        # --- ДОБАВЛЕНО: Реакция на отказ тратить ресурсы ---
                        decline_res = [
                            f"{survivor_name}: 'Понимаю. Надеюсь, ты передумаешь.'",
                            f"{survivor_name}: 'Как хочешь. Удачи тебе.'"
                        ]
                        print(f"{Fore.YELLOW}{random.choice(decline_res)}")
                        # --- КОНЕЦ ДОБАВЛЕНИЯ ---
                else:
                    # --- ИЗМЕНЕНО: Вариативные реакции, если нет ресурсов ---
                    no_res = [
                        f"{survivor_name}: 'Ты не выглядишь достаточно подготовленной для двоих,' - говорит {gender_pronoun}.",
                        f"{survivor_name}: 'У тебя нет даже базовых припасов. Я не пойду с тобой.'",
                        f"{survivor_name}: 'Извини, но я не стану рисковать голодать. Найди еду и воду сначала.'"
                    ]
                    # Выбираем правильную фразу в зависимости от пола
                    if gender_pronoun == 'она':
                        no_res_msg = random.choice(no_res)
                    else:
                        # Заменяем женские окончания на мужские
                        male_no_res = [
                            f"{survivor_name}: 'Ты не выглядишь достаточно подготовленным для двоих,' - говорит {gender_pronoun}.",
                            f"{survivor_name}: 'У тебя нет даже базовых припасов. Я не пойду с тобой.'",
                            f"{survivor_name}: 'Извини, но я не стану рисковать голодать. Найди еду и воду сначала.'"
                        ]
                        no_res_msg = random.choice(male_no_res)
                    print(f"{Fore.YELLOW}{no_res_msg}")
                    # --- КОНЕЦ ИЗМЕНЕНИЯ ---
                # --- ДОБАВЛЕНО ---
                input("Нажмите Enter, чтобы продолжить...")
                # --- КОНЕЦ ДОБАВЛЕНИЯ ---
                self.pass_time(5)
            elif choice == '4':
                # --- ИЗМЕНЕНО: Вариативные прощания ---
                goodbye_dialogues = [
                    f"{Fore.WHITE}{survivor_name}: 'Береги себя. До встречи, если судьба свезёт.'",
                    f"{Fore.WHITE}{survivor_name}: 'Удачи. Надеюсь, ты найдёшь то, что ищешь.'",
                    f"{Fore.WHITE}{survivor_name}: 'Пока. Надеюсь, больше не увидимся в таких местах.'",
                    f"{Fore.WHITE}{survivor_name}: 'Прощай. Пусть тебе повезёт больше, чем мне.'"
                ]
                Game.add_log(f"{Fore.WHITE}Вы попрощались с {survivor_name}.")
                print(f"{random.choice(goodbye_dialogues)}")
                # --- КОНЕЦ ИЗМЕНЕНИЯ ---
                # При выходе добавляем небольшое время и выходим из цикла
                self.pass_time(4)
                break
            else:
                # --- ИЗМЕНЕНО: Вариативные реакции на неверный выбор ---
                wrong_choice = [
                    f"{Fore.RED}{survivor_name}: 'Что? Я не поняла.'",
                    f"{Fore.RED}{survivor_name}: 'Повтори, пожалуйста. Я отвлеклась.'",
                    f"{Fore.RED}{survivor_name}: 'Не шути со мной. Выбирай что-то конкретное.'"
                ]
                # Выбираем правильную фразу в зависимости от пола
                if gender_pronoun == 'она':
                    wrong_msg = random.choice(wrong_choice)
                else:
                    # Заменяем женские окончания на мужские
                    male_wrong_choice = [
                        f"{Fore.RED}{survivor_name}: 'Что? Я не понял.'",
                        f"{Fore.RED}{survivor_name}: 'Повтори, пожалуйста. Я отвлекся.'",
                        f"{Fore.RED}{survivor_name}: 'Не шути со мной. Выбирай что-то конкретное.'"
                    ]
                    wrong_msg = random.choice(male_wrong_choice)
                Game.add_log(f"{Fore.RED}{wrong_msg}")
                # --- КОНЕЦ ИЗМЕНЕНИЯ ---
                # --- ДОБАВЛЕНО ---
                input("Нажмите Enter, чтобы продолжить...")
                # --- КОНЕЦ ДОБАВЛЕНИЯ ---
                self.pass_time(2)
    def manage_companion(self):
        if not self.companion:
            Game.add_log(f"{Fore.RED}У вас нет спутника.")
            return
        Game.game_instance.display_status()
        print(f"\n{Fore.YELLOW}{Style.BRIGHT}--- УПРАВЛЕНИЕ СПУТНИКОМ ---")
        print(f"Ваш спутник: {self.companion['name']} ({self.companion['type']})")
        print(f"Спутник находится: {self.companion['location'].capitalize()}")
        print(f"Уровень доверия: {self.companion['trust']}%")
        print(f"Здоровье спутника: {self.companion['health']}%")
        weapon_status = "нет"
        if self.companion['weapon']['name']:
            weapon_status = f"{self.companion['weapon']['name'].capitalize()} ({self.companion['weapon']['durability']}% прочности)"
        print(f"Оружие спутника: {weapon_status}")
        if self.companion['location'] != 'shelter':
            print(f"Голод спутника: {int(self.companion['hunger'])}%")
            print(f"Жажда спутника: {int(self.companion['thirst'])}%")
        print(f"Инвентарь спутника: {self.companion['inventory']}")
        # --- ДОБАВЛЕНО ---
        if self.companion_task:
            task_end_time_str = self.companion_task['end_time'].strftime('%H:%M')
            print(f"{Fore.CYAN}Спутник выполняет задание '{self.companion_task['type']}' до {task_end_time_str}.")
        # --- КОНЕЦ ДОБАВЛЕНИЯ ---
        print(f"\n{Fore.CYAN}1. Попросить найти еду")
        print(f"2. Попросить найти воду")
        print(f"3. Попросить найти материалы")
        print(f"4. Обменяться вещами")
        print(f"5. Поговорить о чём-нибудь")
        if self.shelter_level > 0:
            if self.companion['location'] == 'follow':
                print("6. Отправить в убежище")
            else:
                print("6. Попросить следовать за вами")
        print("7. Дать оружие спутнику") # New action
        print("8. Спасибо, но мне пора, пока")
        print("9. Отмена")
        choice = input("Ваш выбор: ")
        if choice == '1':
            self.send_companion_on_task('еда')
        elif choice == '2':
            self.send_companion_on_task('вода')
        elif choice == '3':
            self.send_companion_on_task('материалы')
        elif choice == '4':
            self.trade_with_companion()
        elif choice == '5':
            self.companion_dialogue()
        elif choice == '6' and self.shelter_level > 0:
            if self.companion['location'] == 'follow':
                self.companion['location'] = 'shelter'
                Game.add_log(f"{Fore.GREEN}Вы отправили {self.companion['name']} в убежище. Он будет ждать вас там.")
            else:
                self.companion['location'] = 'follow'
                Game.add_log(f"{Fore.GREEN}{self.companion['name']} снова следует за вами.")
        elif choice == '7':
            self.give_companion_weapon() # New function call
        elif choice == '8':
            confirm = input(f"{Fore.RED}Вы уверены, что хотите расстаться с {self.companion['name']}? (да/нет) ")
            if confirm.lower() == 'да':
                Game.add_log(f"{Fore.CYAN}{self.companion['name']}: 'Удачи, друг. Береги себя.'")
                Game.add_log(f"{Fore.CYAN}{self.companion['name']} уходит. Вы снова в одиночестве.")
                self.companion = None
                self.companion_task = None # Отменяем задание при расставании
        elif choice == '9':
            Game.add_log(f"{Fore.WHITE}Действие отменено.")
        else:
            Game.add_log(f"{Fore.RED}Неверный выбор.")
        self.pass_time(10)
    def give_companion_weapon(self):
        Game.game_instance.display_status()
        print(f"\n{Fore.YELLOW}{Style.BRIGHT}--- ПЕРЕДАТЬ ОРУЖИЕ СПУТНИКУ ---")
        available_weapons = [item for item in self.inventory if item in Game.game_instance.weapon_damage]
        if not available_weapons:
            Game.add_log(f"{Fore.RED}У вас нет оружия, чтобы передать.")
            return
        print(f"{Fore.CYAN}Ваше доступное оружие:")
        for i, weapon_name in enumerate(available_weapons):
            durability_info = f" ({self.tool_durability[weapon_name]}% прочности)" if weapon_name in self.tool_durability else ""
            print(f"{i+1}. {weapon_name.capitalize()}{durability_info}")
        choice = input("Выберите номер оружия или 'отмена': ")
        if choice.lower() == 'отмена':
            return
        if choice.isdigit() and 1 <= int(choice) <= len(available_weapons):
            chosen_weapon = available_weapons[int(choice) - 1]
            # Забираем старое оружие у спутника
            old_weapon = self.companion['weapon']['name']
            if old_weapon:
                self.add_item(old_weapon)
                Game.add_log(f"{Fore.CYAN}Вы забрали {old_weapon} у {self.companion['name']} и вернули его в свой инвентарь.")
            # Передаем новое оружие
            self.remove_item(chosen_weapon)
            self.companion['weapon']['name'] = chosen_weapon
            self.companion['weapon']['durability'] = self.tool_durability.get(chosen_weapon, 0)
            if chosen_weapon in self.tool_durability:
                del self.tool_durability[chosen_weapon]
            Game.add_log(f"{Fore.GREEN}Вы передали {chosen_weapon} {self.companion['name']}. Он выглядит более уверенно!")
        else:
            Game.add_log(f"{Fore.RED}Неверный выбор.")
        self.pass_time(10)
    # --- ИЗМЕНЕНО ---
    def send_companion_on_task(self, task_type):
        if self.companion['location'] != 'follow':
            Game.add_log(f"{Fore.RED}Ваш спутник находится в убежище и не может выполнять задания.")
            return
        if self.companion_task:
            Game.add_log(f"{Fore.RED}Ваш спутник уже выполняет задание '{self.companion_task['type']}'.")
            return
        Game.add_log(f"{Fore.CYAN}Вы просите {self.companion['name']} поискать {task_type}.")
        # Определяем продолжительность задания
        task_duration = random.randint(30, 60) # Минуты
        end_time = self.time + timedelta(minutes=task_duration)
        # Создаем задание
        self.companion_task = {
            'type': task_type,
            'end_time': end_time,
            'found_items': [] # Список найденных предметов
        }
        Game.add_log(f"{Fore.CYAN}{self.companion['name']} отправляется на задание. Он вернется примерно в {end_time.strftime('%H:%M')}.")
        # Время не проходит здесь, игрок может заниматься другими делами
        # self.pass_time(task_duration) # Убираем это, так как задание выполняется в фоне
    # --- КОНЕЦ ИЗМЕНЕНИЯ ---
    def trade_with_companion(self):
        Game.game_instance.display_status()
        print(f"\n{Fore.YELLOW}{Style.BRIGHT}--- ОБМЕН С {self.companion['name'].upper()} ---")
        # Показать инвентари
        print(f"\n{Fore.CYAN}Ваш инвентарь:")
        if not self.inventory:
            print("  - Пусто")
        else:
            for item, count in self.inventory.items():
                print(f"  - {item.capitalize()}: {count} шт.")
        print(f"\n{Fore.CYAN}Инвентарь {self.companion['name']}:")
        if not self.companion['inventory']:
            print("  - Пусто")
        else:
            for item, count in self.companion['inventory'].items():
                print(f"  - {item.capitalize()}: {count} шт.")
        print(f"\n{Fore.YELLOW}1. Взять предмет у {self.companion['name']}")
        print(f"2. Дать предмет {self.companion['name']}")
        print("3. Отмена")
        choice = input("Ваш выбор: ")
        if choice == '1':
            item_to_take = input(f"Какой предмет хотите взять у {self.companion['name']}? ").lower()
            if self.remove_item_from_companion_inventory(item_to_take):
                self.add_item(item_to_take)
                Game.add_log(f"{Fore.GREEN}Вы взяли {item_to_take} у {self.companion['name']}.")
                self.companion['trust'] = min(100, self.companion['trust'] + 2)
            else:
                Game.add_log(f"{Fore.RED}У {self.companion['name']} этого нет.")
                self.companion['trust'] = max(0, self.companion['trust'] - 2)
        elif choice == '2':
            item_to_give = input(f"Какой предмет хотите дать {self.companion['name']}? ").lower()
            if self.remove_item(item_to_give):
                self.add_item_to_companion_inventory(item_to_give)
                Game.add_log(f"{Fore.GREEN}Вы дали {item_to_give} {self.companion['name']}.")
                self.companion['trust'] = min(100, self.companion['trust'] + 5)
            else:
                Game.add_log(f"{Fore.RED}У вас нет этого предмета.")
        self.pass_time(5)
    def companion_dialogue(self):
        dialogue_options = [
            f"{self.companion['name']}: 'Иногда мне кажется, что я никогда не забуду вкус нормальной еды. А ты?'",
            f"{self.companion['name']}: 'Слышал что-нибудь о других выживших? Было бы неплохо найти еще кого-нибудь.'",
            f"{self.companion['name']}: 'Я скучаю по тому, как раньше просто сидел на диване и смотрел телевизор. Теперь это кажется мечтой.'",
            f"{self.companion['name']}: 'Кстати, спасибо за твой сухпай. Без него я бы не выжил.'",
            f"{self.companion['name']}: 'Будь осторожен, в этой местности много диких зверей.'",
            f"{self.companion['name']}: 'Ты знаешь, раньше у меня была собака. Я до сих пор помню её... Она была очень умная.'",
            f"{self.companion['name']}: 'Мне приснился вчерашний мир. Я проснулся, и было так тяжело.'",
            f"{self.companion['name']}: 'Помнишь, как раньше можно было просто пойти в магазин и купить еду? Как это было просто...'",
            f"{self.companion['name']}: 'Я боюсь. Просто... боюсь, что мы никогда не найдём безопасное место.'",
            f"{self.companion['name']}: 'Спасибо, что ты со мной. Не знаю, что бы я делал один.'"
        ]
        trust_level = self.companion['trust']
        if trust_level >= 80:
            Game.add_log(f"{Fore.GREEN}{self.companion['name']} выглядит очень расслабленным рядом с вами. Его доверие высоко.")
            dialogue_options.extend([
                f"{self.companion['name']}: 'Я доверяю тебе. Ты хороший человек. Надеюсь, мы найдем что-то вместе.'",
                f"{self.companion['name']}: 'Ты единственный человек, которого я встретил, кто не пытался меня ограбить или убить. Спасибо.'"
            ])
        elif trust_level <= 20:
            Game.add_log(f"{Fore.RED}{self.companion['name']} кажется напряженным. Его доверие низкое.")
            dialogue_options.extend([
                f"{self.companion['name']}: 'Я не доверяю тебе. Будь осторожен, когда пытаешься обмануть меня.'",
                f"{self.companion['name']}: 'У меня нет времени на пустые разговоры. Давай просто найдём то, что нам нужно, и разойдёмся.'"
            ])
        dialogue_choice = random.choice(dialogue_options)
        Game.add_log(f"\n{Fore.CYAN}{Style.BRIGHT}--- РАЗГОВОР С {self.companion['name'].upper()} ---")
        print(f"{Fore.WHITE}{dialogue_choice}")
        print(f"\n{Fore.CYAN}1. Спросить о тактике выживания")
        print(f"2. Рассказать о своем прошлом")
        print(f"3. Просто молчать")
        user_choice = input("Ваш выбор: ")
        if user_choice == '1':
            Game.add_log(f"{Fore.WHITE}{self.companion['name']}: 'Всегда держись подальше от больших городов. В лесу больше еды, но и опасностей там хватает. Лучше всего — маленькие заброшенные деревни.'")
            self.companion['trust'] = min(100, self.companion['trust'] + 2)
        elif user_choice == '2':
            Game.add_log(f"{Fore.WHITE}Вы рассказываете о своем прошлом. {self.companion['name']} слушает вас внимательно.")
            self.companion['trust'] = min(100, self.companion['trust'] + 5)
        elif user_choice == '3':
            Game.add_log(f"{Fore.WHITE}Вы просто молча смотрите на огонь. {self.companion['name']} делает то же самое.")
            self.companion['trust'] = max(0, self.companion['trust'] - 1)
        self.pass_time(10)
    def explore(self):
        Game.add_log(f"{Fore.YELLOW}Вы исследуете {self.currentLocation}.")
        # Вероятность найти записи дневника 5%
        if random.random() < 0.05 and len(self.journal_entries_found) < len(Game.game_instance.journal_pool):
            new_entry = random.choice([entry for entry in Game.game_instance.journal_pool if entry not in self.journal_entries_found])
            self.journal_entries_found.append(new_entry)
            Game.add_log(f"{Fore.MAGENTA}Вы нашли старую, потрепанную страницу дневника! Вы можете прочитать её в меню.")
        # Вероятность нападения 7%
        if random.random() < 0.07:
            self.encounter_event()
            return
        found_items = []
        loot_pool = Game.game_instance.location_resources[self.currentLocation]
        if self.fatigue >= 80:
            Game.add_log(f"{Fore.RED}Вы слишком устали, чтобы исследовать местность эффективно. Вы ничего не нашли.")
        else:
            items_to_find = random.randint(1, 3)
            # --- ИЗМЕНЕНО: Бонус к поиску от фонаря ---
            flashlight_bonus = 0
            if self.inventory.get('фонарь', 0) > 0 and self.tool_durability.get('фонарь', 0) > 0:
                flashlight_bonus = 1
                # Снижение прочности фонаря
                self.tool_durability['фонарь'] = max(0, self.tool_durability['фонарь'] - 1)
                if self.tool_durability['фонарь'] <= 0:
                    Game.add_log(f"{Fore.RED}Ваш фонарь сломался!")
                    self.remove_item('фонарь')
            # --- КОНЕЦ ИЗМЕНЕНИЯ ---
            items_to_find += flashlight_bonus
            
            if self.companion and self.companion['location'] == 'follow':
                items_to_find += 1 # Спутник помогает найти больше
            for _ in range(items_to_find):
                if not loot_pool:
                    break
                item = random.choice(loot_pool)
                self.add_item(item)
                found_items.append(item)
            if found_items:
                Game.add_log(f"{Fore.GREEN}Вы нашли: {', '.join(found_items)}.")
            else:
                Game.add_log(f"{Fore.WHITE}Ничего интересного не найдено.")
        self.pass_time(random.randint(45, 75))
    def encounter_event(self):
        enemies = {}
        if self.currentLocation == 'лес':
            enemies = {'дикий волк': {'health': 30, 'damage': random.randint(5, 15)}}
        elif self.currentLocation == 'город':
            enemies = {'мародер': {'health': 50, 'damage': random.randint(10, 20)}, 'мутант': {'health': 70, 'damage': random.randint(15, 30)}}
        elif self.currentLocation == 'заброшенная деревня':
            enemies = {'мародер': {'health': 50, 'damage': random.randint(10, 20)}}
        elif self.currentLocation == 'шахта':
            enemies = {'мутант': {'health': 70, 'damage': random.randint(15, 30)}}
        if enemies:
            enemy_type, stats = random.choice(list(enemies.items()))
            enemy_health = stats['health']
            enemy_damage = stats['damage']
            Game.add_log(f"{Fore.RED}Опасность! Вы столкнулись с {enemy_type}ом!")
            self.start_combat(enemy_type, enemy_health, enemy_damage)
        else:
            Game.add_log(f"{Fore.CYAN}Вы слышите шорох в кустах, но никто не появляется.")
    def start_combat(self, enemy_type, enemy_health, enemy_damage):
        Game.add_log(f"{Fore.RED}{Style.BRIGHT}НАЧАЛСЯ БОЙ С {enemy_type.upper()}!")
        while enemy_health > 0 and self.health > 0 and (not self.companion or self.companion['health'] > 0):
            Game.game_instance.display_status()
            print(f"\n{Fore.YELLOW}--- БОЙ С {enemy_type.upper()} ---")
            print(f"{enemy_type.capitalize()} Здоровье: {Game.game_instance.progress_bar(enemy_health, 100, length=15)} {enemy_health}%")
            print(f"{Fore.YELLOW}Ваше здоровье: {self.health}%")
            print(f"\n{Fore.CYAN}1. Атаковать")
            print(f"2. Убежать")
            print(f"3. Защититься (снижает урон от следующей атаки)")
            print(f"4. Использовать предмет")
            # --- ДОБАВЛЕНО: Новые действия в бою ---
            print(f"5. Спрятаться (попытка избежать урона, но с шансом пропустить ход)")
            if self.companion and self.companion['location'] == 'follow' and self.companion['health'] > 0:
                print(f"6. Приказать спутнику атаковать")
                print(f"7. Приказать спутнику отвлечь врага")
            # --- КОНЕЦ ДОБАВЛЕНИЯ ---
            choice = input("Ваш выбор: ")
            # Атака игрока
            if choice == '1':
                weapon = None
                if 'самодельный топор' in self.inventory:
                    weapon = 'самодельный топор'
                elif 'нож' in self.inventory:
                    weapon = 'нож'
                if not weapon:
                    Game.add_log(f"{Fore.RED}У вас нет оружия! Вы наносите удар кулаками.")
                    player_damage = random.randint(1, 5)
                else:
                    player_damage = random.randint(10, 25)
                    # --- ИЗМЕНЕНО ---
                    # Исправление KeyError: Проверяем существование ключа перед доступом
                    if weapon in self.tool_durability:
                        current_durability = self.tool_durability[weapon]
                    else:
                        # Если ключа нет (например, для нового предмета), используем значение по умолчанию
                        current_durability = self.default_durability.get(weapon, 100)
                    self.tool_durability[weapon] = max(0, current_durability - 5)
                    # --- КОНЕЦ ИЗМЕНЕНИЯ ---
                    Game.add_log(f"{Fore.GREEN}Вы атаковали с помощью {weapon}. Прочность: {self.tool_durability[weapon]}%")
                    if self.tool_durability[weapon] <= 0:
                        Game.add_log(f"{Fore.RED}Ваш {weapon} сломался!")
                        self.remove_item(weapon)
                        # Удаляем прочность сломанного предмета
                        if weapon in self.tool_durability:
                            del self.tool_durability[weapon]
                if random.random() > 0.3:
                    enemy_health -= player_damage
                    Game.add_log(f"{Fore.GREEN}Вы нанесли {player_damage} урона {enemy_type}у!")
                else:
                    Game.add_log(f"{Fore.YELLOW}Вы промахнулись!")
                # Атака спутника
                if self.companion and self.companion['location'] == 'follow' and self.companion['health'] > 0:
                    companion_damage = random.randint(5, 10)
                    # --- ИЗМЕНЕНО ---
                    weapon_name = self.companion['weapon']['name']
                    if weapon_name: # Проверяем, есть ли оружие и не None ли оно
                        weapon_durability = self.companion['weapon']['durability']
                        # Проверяем, есть ли урон для этого оружия
                        weapon_damage_bonus = Game.game_instance.weapon_damage.get(weapon_name, 0)
                        companion_damage += weapon_damage_bonus
                        Game.add_log(f"{Fore.CYAN}{self.companion['name']} атакует с помощью {weapon_name}!")
                        # Снижение прочности оружия спутника
                        self.companion['weapon']['durability'] = max(0, weapon_durability - random.randint(5, 10))
                        if self.companion['weapon']['durability'] <= 0:
                            Game.add_log(f"{Fore.RED}Оружие спутника, {weapon_name}, сломалось!")
                            self.companion['weapon'] = {'name': None, 'durability': 0}
                    else:
                        Game.add_log(f"{Fore.CYAN}{self.companion['name']} атакует голыми руками.")
                    # --- КОНЕЦ ИЗМЕНЕНИЯ ---
                    if random.random() > 0.2:
                        enemy_health -= companion_damage
                        Game.add_log(f"{Fore.CYAN}{self.companion['name']} наносит {companion_damage} урона {enemy_type}у!")
                    else:
                        Game.add_log(f"{Fore.CYAN}{self.companion['name']} промахнулся!")
            # Попытка убежать
            elif choice == '2':
                Game.add_log(f"{Fore.CYAN}Вы пытаетесь убежать...")
                if random.random() < 0.6:
                    Game.add_log(f"{Fore.GREEN}Вам удалось сбежать!")
                    self.lose_fatigue(20)
                    if random.random() < 0.2: # 20% шанс получить травму при побеге
                        self.injuries['рана'] = random.randint(15, 30)
                        Game.add_log(f"{Fore.RED}Вы споткнулись и получили рану во время побега!")
                    break
                else:
                    Game.add_log(f"{Fore.RED}Не удалось сбежать! {enemy_type.capitalize()} атакует.")
                    self.lose_health(enemy_damage)
            # Защита
            elif choice == '3':
                Game.add_log(f"{Fore.CYAN}Вы защищаетесь, готовясь к атаке противника.")
                protected_damage = max(0, enemy_damage - random.randint(5, 15))
                self.lose_health(protected_damage)
                Game.add_log(f"{Fore.RED}{enemy_type.capitalize()} наносит вам {protected_damage} урона!")
            elif choice == '4':
                self.use_item_menu()
                self.pass_time(5)
                continue
            # --- ДОБАВЛЕНО: Спрятаться ---
            elif choice == '5':
                Game.add_log(f"{Fore.CYAN}Вы пытаетесь спрятаться...")
                if random.random() < 0.4: # 40% шанс успешно спрятаться
                    Game.add_log(f"{Fore.GREEN}Вам удалось спрятаться! {enemy_type.capitalize()} не может вас достать.")
                    # Шанс пропустить следующий ход
                    if random.random() < 0.3: # 30% шанс пропустить ход
                        Game.add_log(f"{Fore.YELLOW}Вы затаились и пропускаете следующий ход.")
                        self.pass_time(5)
                        continue # Пропускаем ответную атаку врага
                else:
                    Game.add_log(f"{Fore.RED}Вам не удалось спрятаться! {enemy_type.capitalize()} замечает вас.")
                    # Шанс получить немного урона
                    if random.random() < 0.5: # 50% шанс получить урон при неудачной попытке
                        damage_taken = enemy_damage // 2 # Половина урона
                        self.lose_health(damage_taken)
                        Game.add_log(f"{Fore.RED}{enemy_type.capitalize()} наносит вам {damage_taken} урона!")
            # --- КОНЕЦ ДОБАВЛЕНИЯ ---
            # --- ДОБАВЛЕНО: Приказать спутнику атаковать ---
            elif choice == '6' and self.companion and self.companion['location'] == 'follow' and self.companion['health'] > 0:
                Game.add_log(f"{Fore.CYAN}Вы приказываете {self.companion['name']} атаковать!")
                companion_damage = random.randint(8, 15) # Бонус к урону от приказа
                weapon_name = self.companion['weapon']['name']
                if weapon_name:
                    weapon_durability = self.companion['weapon']['durability']
                    weapon_damage_bonus = Game.game_instance.weapon_damage.get(weapon_name, 0)
                    companion_damage += weapon_damage_bonus
                    Game.add_log(f"{Fore.CYAN}{self.companion['name']} атакует с помощью {weapon_name}!")
                    # Снижение прочности оружия спутника
                    self.companion['weapon']['durability'] = max(0, weapon_durability - random.randint(3, 8))
                    if self.companion['weapon']['durability'] <= 0:
                        Game.add_log(f"{Fore.RED}Оружие спутника, {weapon_name}, сломалось!")
                        self.companion['weapon'] = {'name': None, 'durability': 0}
                else:
                    Game.add_log(f"{Fore.CYAN}{self.companion['name']} атакует голыми руками.")
                
                if random.random() > 0.1: # 90% шанс попасть
                    enemy_health -= companion_damage
                    Game.add_log(f"{Fore.CYAN}{self.companion['name']} наносит {companion_damage} урона {enemy_type}у!")
                    # Шанс, что враг атакует спутника
                    if random.random() < 0.6: # 60% шанс, что враг атакует спутника
                        self.companion['health'] = max(0, self.companion['health'] - enemy_damage)
                        Game.add_log(f"{Fore.RED}{enemy_type.capitalize()} нападает на {self.companion['name']}, нанося {enemy_damage} урона!")
                    else:
                        self.lose_health(enemy_damage // 2) # Половина урона игроку
                        Game.add_log(f"{Fore.RED}{enemy_type.capitalize()} наносит вам {enemy_damage // 2} урона!")
                else:
                    Game.add_log(f"{Fore.CYAN}{self.companion['name']} промахнулся!")
                    self.lose_health(enemy_damage)
            # --- КОНЕЦ ДОБАВЛЕНИЯ ---
            # --- ДОБАВЛЕНО: Приказать спутнику отвлечь ---
            elif choice == '7' and self.companion and self.companion['location'] == 'follow' and self.companion['health'] > 0:
                Game.add_log(f"{Fore.CYAN}Вы приказываете {self.companion['name']} отвлечь врага!")
                if random.random() < 0.7: # 70% шанс успеха
                    Game.add_log(f"{Fore.CYAN}{self.companion['name']} успешно отвлекает {enemy_type}а!")
                    # Враг атакует спутника
                    self.companion['health'] = max(0, self.companion['health'] - enemy_damage)
                    Game.add_log(f"{Fore.RED}{enemy_type.capitalize()} нападает на {self.companion['name']}, нанося {enemy_damage} урона!")
                    # Игрок получает бонус к следующей атаке
                    Game.add_log(f"{Fore.GREEN}Вы получаете возможность нанести критический удар!")
                    # Следующая атака игрока будет с бонусом
                    # Это реализуется в следующем ходу, если игрок выберет атаку
                else:
                    Game.add_log(f"{Fore.RED}{self.companion['name']} не смог отвлечь {enemy_type}а!")
                    self.lose_health(enemy_damage)
            # --- КОНЕЦ ДОБАВЛЕНИЯ ---
            else:
                Game.add_log(f"{Fore.RED}Неверный выбор.")
                self.pass_time(1)
                continue
            # Ответная атака врага
            if enemy_health > 0:
                if random.random() < 0.7: # 70% шанс, что враг атакует игрока
                    self.lose_health(enemy_damage)
                    Game.add_log(f"{Fore.RED}{enemy_type.capitalize()} наносит вам {enemy_damage} урона!")
                else: # 30% шанс, что враг атакует спутника
                    if self.companion and self.companion['location'] == 'follow' and self.companion['health'] > 0:
                        self.companion['health'] = max(0, self.companion['health'] - enemy_damage)
                        Game.add_log(f"{Fore.RED}{enemy_type.capitalize()} нападает на {self.companion['name']}, нанося {enemy_damage} урона!")
                    else:
                        self.lose_health(enemy_damage)
                        Game.add_log(f"{Fore.RED}{enemy_type.capitalize()} наносит вам {enemy_damage} урона!")
            self.pass_time(5)
            input("\nНажмите Enter, чтобы продолжить бой...")
        # Результаты боя
        if self.health <= 0:
            Game.add_log(f"{Fore.RED}{Style.BRIGHT}ВЫ БЫЛИ ПОВЕРЖЕНЫ {enemy_type.upper()}!")
        elif self.companion and self.companion['health'] <= 0:
            Game.add_log(f"{Fore.RED}{Style.BRIGHT}ВАШ СПУТНИК, {self.companion['name'].upper()}, БЫЛ ПОВЕРЖЕН!")
            Game.add_log(f"{Fore.RED}Вы оставляете его тело и бежите в ужасе...")
            self.companion = None
            self.companion_task = None # Отменяем задание при смерти
        elif enemy_health <= 0:
            Game.add_log(f"{Fore.GREEN}{Style.BRIGHT}ВЫ ПОБЕДИЛИ {enemy_type.upper()}!")
            self.add_item('ткань', 2)
            self.add_item('металлолом', 1)
        self.pass_time(30)
    def sleep(self):
        if self.fatigue == 0:
            Game.add_log(f"{Fore.YELLOW}Вы не чувствуете усталости. Нет смысла спать.")
            return
        sleep_duration = min(60 * 8, int(self.fatigue) * 5)
        health_gain = 15
        fatigue_reduction = 100
        # --- ИЗМЕНЕНО: Бонус к сну от спальника ---
        if self.inventory.get('спальник', 0) > 0:
            health_gain += 10 # Дополнительное здоровье
            fatigue_reduction = min(100, fatigue_reduction + 20) # Больше восстановление
            Game.add_log(f"{Fore.CYAN}Спальник делает ваш сон более комфортным.")
        # --- КОНЕЦ ИЗМЕНЕНИЯ ---
        if self.shelter_level > 0:
            Game.add_log(f"{Fore.CYAN}Вы ложитесь спать в своем надежном убежище. Вы чувствуете себя в безопасности.")
            self.pass_time(sleep_duration)
            self.lose_fatigue(fatigue_reduction)
            self.gain_health(health_gain + self.shelter_level * 5) # Больше здоровья в убежище
            # --- ДОБАВЛЕНО ---
            # Спутник тоже отдыхает, если он в убежище или следует за игроком
            if self.companion:
                if self.companion['location'] == 'shelter' or self.companion['location'] == 'follow':
                    self.companion['fatigue'] = max(0, self.companion['fatigue'] - fatigue_reduction)
                    self.companion['health'] = min(100, self.companion['health'] + (health_gain // 2))
                    Game.add_log(f"{Fore.CYAN}{self.companion['name']} тоже хорошо выспался.")
            # --- КОНЕЦ ДОБАВЛЕНИЯ ---
        else:
            Game.add_log(f"{Fore.CYAN}Вы ложитесь спать на земле. Это не очень удобно, но лучше, чем ничего.")
            self.pass_time(sleep_duration)
            self.lose_fatigue(fatigue_reduction)
            self.gain_health(health_gain)
        Game.add_log(f"{Fore.GREEN}Вы проснулись, чувствуете себя отдохнувшим.")
    def change_location(self):
        Game.game_instance.display_status()
        print(f"\n{Fore.YELLOW}{Style.BRIGHT}--- ПЕРЕМЕЩЕНИЕ ---")
        connections = Game.game_instance.config['locations'][self.currentLocation]['connections']
        for i, loc in enumerate(connections):
            print(f"{i+1}. {loc.capitalize()}")
        if self.shelter_level > 0 and self.currentLocation != 'убежище':
            print(f"{len(connections)+1}. Вернуться в убежище")
        print(f"{len(connections)+1 + (1 if self.shelter_level > 0 and self.currentLocation != 'убежище' else 0)}. Отмена")
        choice = input("Выберите новую локацию: ")
        if choice.isdigit():
            choice = int(choice)
            if 1 <= choice <= len(connections):
                new_location = connections[choice - 1]
                self.currentLocation = new_location
                Game.add_log(f"{Fore.GREEN}Вы успешно переместились в {new_location.capitalize()}.")
                self.pass_time(random.randint(20, 40))
            elif self.shelter_level > 0 and self.currentLocation != 'убежище' and choice == len(connections) + 1:
                self.currentLocation = 'убежище'
                Game.add_log(f"{Fore.GREEN}Вы вернулись в свое убежище.")
                self.pass_time(5)
            else:
                Game.add_log(f"{Fore.RED}Неверный выбор.")
        else:
            Game.add_log(f"{Fore.RED}Неверный ввод.")
    def fish(self):
        if self.currentLocation != 'река':
            Game.add_log(f"{Fore.RED}Вы не можете ловить рыбу здесь. Для этого нужна река.")
            return
        if self.fatigue >= 80:
            Game.add_log(f"{Fore.RED}Вы слишком устали, чтобы рыбачить. Отдохните.")
            return
        if random.random() < 0.6:
            self.add_item('рыба')
            Game.add_log(f"{Fore.GREEN}Вы поймали рыбу! Теперь ее можно приготовить.")
        else:
            Game.add_log(f"{Fore.WHITE}Рыба не клюет. Попробуйте еще раз.")
        self.pass_time(random.randint(30, 60))
    def chop_wood(self):
        if self.currentLocation != 'лес':
            Game.add_log(f"{Fore.RED}Вы не можете рубить деревья здесь. Для этого нужен лес.")
            return
        if self.fatigue >= 80:
            Game.add_log(f"{Fore.RED}Вы слишком устали, чтобы рубить деревья. Отдохните.")
            return
        # Проверяем наличие топора в инвентаре (количество > 0)
        axe_inventory = [item for item in ['топор', 'самодельный топор'] if self.inventory.get(item, 0) > 0]
        if not axe_inventory:
            Game.add_log(f"{Fore.RED}Вам нужен топор, чтобы рубить деревья. Попробуйте создать его.")
            return
        axe_type = 'топор' if 'топор' in axe_inventory else 'самодельный топор'
        # Если прочность не установлена — инициализируем её значением по умолчанию
        if axe_type not in self.tool_durability:
            self.tool_durability[axe_type] = self.default_durability.get(axe_type, 50)
        # Уменьшаем прочность и проверяем поломку
        self.tool_durability[axe_type] = max(0, self.tool_durability[axe_type] - 10)
        if self.tool_durability[axe_type] <= 0:
            Game.add_log(f"{Fore.RED}Ваш {axe_type} сломался!")
            # Корректно удаляем предмет из инвентаря и прочности
            if self.remove_item(axe_type):
                pass
            else:
                # Если remove_item по каким-то причинам не сработал, обнулим количество
                self.inventory[axe_type] = 0
            self.tool_durability.pop(axe_type, None)
            self.pass_time(5)
            return
        logs_found = random.randint(1, 3)
        self.add_item('бревно', logs_found)
        Game.add_log(f"{Fore.GREEN}Вы успешно срубили дерево и получили {logs_found} бревен.")
        Game.add_log(f"Прочность {axe_type} теперь {self.tool_durability[axe_type]}%")
        self.pass_time(random.randint(40, 70))
    def bonfire_menu(self):
        Game.game_instance.display_status()
        print(f"\n{Fore.YELLOW}{Style.BRIGHT}--- МЕНЮ КОСТРА ---")
        if self.bonfire_status == 'out':
            print(f"{Fore.WHITE}Костер потух. Его можно разжечь.")
            if self.inventory.get('зажигалка', 0) > 0 and self.inventory.get('палки', 0) >= 2:
                print(f"{Fore.GREEN}1. Разжечь костер (требуется: 2 палки, зажигалка)")
            else:
                print(f"{Fore.RED}1. Разжечь костер (не хватает ресурсов)")
            print("2. Отмена")
            choice = input("Ваш выбор: ")
            if choice == '1':
                self.start_bonfire()
            return
        elif self.bonfire_status == 'smoldering':
            print(f"{Fore.YELLOW}Костер тлеет. Его можно снова разжечь или поддержать.")
            if self.inventory.get('палки', 0) >= 1:
                print(f"{Fore.GREEN}1. Снова разжечь костер (требуется: 1 палка)")
            else:
                print(f"{Fore.RED}1. Снова разжечь костер (не хватает палок)")
            print("2. Отмена")
            choice = input("Ваш выбор: ")
            if choice == '1':
                self.reignite_bonfire()
            return
        elif self.bonfire_status == 'active':
            print(f"{Fore.GREEN}Костер горит. Потухнет в {self.bonfireEndTime.strftime('%H:%M')}.")
            print(f"{Fore.CYAN}Что вы хотите сделать у костра?")
            recipes = {
                'жареная рыба': {'рыба': 1},
                'суп': {'вода': 1, 'грибы': 1, 'котелок': 1},
                'жареные грибы': {'грибы': 1},
                'травяной настой': {'медицинские травы': 2, 'вода': 1, 'котелок': 1},
                'очищенная вода': {'грязная вода': 1, 'котелок': 1}
            }
            if self.inventory.get('палки', 0) > 0:
                print(f"{Fore.YELLOW}0. Поддерживать огонь (требуется 1 палка)")
            # Новый блок отображения рецептов
            for i, (item, recipe) in enumerate(recipes.items()):
                can_craft = all(self.inventory.get(ingr, 0) >= count for ingr, count in recipe.items())
                status_color = Fore.GREEN if can_craft else Fore.RED
                status_text = "[ГОТОВО]" if can_craft else "[НЕТ РЕСУРСОВ]"
                print(f"{status_color}{i+1}. Приготовить {item.capitalize()} {status_text}")
                ingredient_texts = []
                for ingr, count in recipe.items():
                    ingr_color = Fore.GREEN if self.inventory.get(ingr, 0) >= count else Fore.RED
                    ingredient_texts.append(f"{ingr_color}{ingr.capitalize()} ({self.inventory.get(ingr, 0)}/{count})")
                print(f"   Требуется: {', '.join(ingredient_texts)}{Style.RESET_ALL}")
            print(f"{len(recipes) + 1}. Отмена")
            choice = input("Ваш выбор: ")
            if choice.isdigit():
                choice = int(choice)
                if choice == 0 and self.inventory.get('палки', 0) > 0:
                    self.maintain_bonfire()
                elif 1 <= choice <= len(recipes):
                    item_to_cook = list(recipes.keys())[choice - 1]
                    self.cook_on_bonfire(item_to_cook)
                elif choice == len(recipes) + 1:
                    return
                else:
                    Game.add_log(f"{Fore.RED}Неверный выбор.")
            else:
                Game.add_log(f"{Fore.RED}Неверный ввод.")
    def start_bonfire(self):
        if self.inventory.get('зажигалка', 0) > 0 and self.inventory.get('палки', 0) >= 2:
            self.remove_item('палки', 2)
            self.bonfire_status = 'active'
            self.bonfireEndTime = self.time + timedelta(hours=3)
            Game.add_log(f"{Fore.GREEN}Костер успешно разожжен! Он будет гореть 3 часа.")
        else:
            Game.add_log(f"{Fore.RED}Вам нужна зажигалка и хотя бы 2 палки, чтобы разжечь костер.")
        self.pass_time(5)
    def reignite_bonfire(self):
        if self.inventory.get('палки', 0) >= 1:
            self.remove_item('палки', 1)
            self.bonfire_status = 'active'
            self.bonfireEndTime = self.time + timedelta(hours=3)
            Game.add_log(f"{Fore.GREEN}Вы снова разожгли костер! Он будет гореть 3 часа.")
        else:
            Game.add_log(f"{Fore.RED}Вам нужна хотя бы 1 палка.")
        self.pass_time(5)
    def maintain_bonfire(self):
        if self.inventory.get('палки', 0) >= 1:
            self.remove_item('палки', 1)
            self.bonfireEndTime += timedelta(hours=1)
            Game.add_log(f"{Fore.GREEN}Вы добавили дров в костер. Время горения продлено на 1 час.")
        else:
            Game.add_log(f"{Fore.RED}Вам нужны палки, чтобы поддерживать огонь.")
        self.pass_time(10)
    def cook_on_bonfire(self, item_to_cook):
        recipes = {
            'жареная рыба': {'рыба': 1},
            'суп': {'вода': 1, 'грибы': 1, 'котелок': 1},
            'жареные грибы': {'грибы': 1},
            'травяной настой': {'медицинские травы': 2, 'вода': 1, 'котелок': 1},
            'очищенная вода': {'грязная вода': 1, 'котелок': 1}
        }
        recipe = recipes[item_to_cook]
        has_ingredients = all(self.inventory.get(ingr, 0) >= count for ingr, count in recipe.items())
        if has_ingredients:
            for ingredient, amount in recipe.items():
                if ingredient != 'котелок': # Котелок не тратится
                    self.remove_item(ingredient, amount)
            if item_to_cook == 'очищенная вода':
                self.add_item('вода')
                Game.add_log(f"{Fore.GREEN}Вы очистили грязную воду. Теперь у вас есть чистая вода!")
            else:
                self.add_item(item_to_cook)
                Game.add_log(f"{Fore.GREEN}Вы успешно приготовили {item_to_cook}!")
            self.pass_time(30)
        else:
            Game.add_log(f"{Fore.RED}Не хватает ингредиентов.")
    def craft_menu(self):
        Game.game_instance.display_status()
        print(f"\n{Fore.YELLOW}{Style.BRIGHT}--- МЕНЮ КРАФТА ---")
        craft_options = {
            'самодельный топор': {'камень': 1, 'палки': 1, 'веревка': 1},
            'самодельное копье': {'палки': 2, 'камень': 1, 'веревка': 1},
            'веревка': {'ткань': 2},
            'фильтр для воды': {'ткань': 1, 'камень': 1},
            'бинт': {'ткань': 2},
            'антисептик': {'лекарство': 1, 'вода': 1, 'металлолом': 1},
            'ловушка': {'палки': 3, 'ткань': 1, 'камень': 1},
            'спальник': {'ткань': 5}, # Заменено: мешок -> спальник
            'аптечка': {'бинт': 2, 'антисептик': 1, 'лекарство': 1},
            'фонарь': {'стекло': 1, 'металлолом': 2, 'батарейки': 2},
            # Убрано: 'самодельный компас': {'магнит': 1, 'металлолом': 2}
        }
        for i, (item, recipe) in enumerate(craft_options.items()):
            can_craft = True
            ingredients = []
            for ingredient, amount in recipe.items():
                if self.inventory.get(ingredient, 0) < amount:
                    ingredients.append(f"{Fore.RED}{ingredient.capitalize()} ({self.inventory.get(ingredient, 0)}/{amount})")
                    can_craft = False
                else:
                    ingredients.append(f"{Fore.GREEN}{ingredient.capitalize()} ({self.inventory.get(ingredient, 0)}/{amount})")
            status = f"{Fore.GREEN}[ГОТОВО]{Style.RESET_ALL}" if can_craft else f"{Fore.RED}[НЕТ РЕСУРСОВ]{Style.RESET_ALL}"
            print(f"{i+1}. {item.capitalize()} {status}")
            print(f"   Требуется: {', '.join(ingredients)}{Style.RESET_ALL}")
        print(f"{len(craft_options)+1}. Отмена")
        choice = input("Введите номер предмета для создания или 'отмена': ")
        if choice.isdigit():
            choice = int(choice)
            if 1 <= choice <= len(craft_options):
                item_to_craft = list(craft_options.keys())[choice - 1]
                # --- ИЗМЕНЕНО ---
                # Запрашиваем количество
                try:
                    amount_str = input(f"Сколько штук {item_to_craft} создать? (по умолчанию 1): ").strip()
                    if amount_str == "":
                        amount = 1
                    else:
                        amount = int(amount_str)
                    if amount > 0:
                         self.craft_item(item_to_craft, amount)
                    else:
                        Game.add_log(f"{Fore.RED}Неверное количество.")
                except ValueError:
                    Game.add_log(f"{Fore.RED}Неверный ввод количества.")
                # --- КОНЕЦ ИЗМЕНЕНИЯ ---
            elif choice == len(craft_options) + 1:
                return
            else:
                Game.add_log(f"{Fore.RED}Неверный выбор.")
        else:
            Game.add_log(f"{Fore.RED}Неверный ввод.")
    # --- ИЗМЕНЕНИЕ ---
    def craft_item(self, item_to_craft, amount=1): # Добавлен параметр amount
        craft_options = {
            'самодельный топор': {'камень': 1, 'палки': 1, 'веревка': 1},
            'самодельное копье': {'палки': 2, 'камень': 1, 'веревка': 1},
            'веревка': {'ткань': 2},
            'фильтр для воды': {'ткань': 1, 'камень': 1},
            'бинт': {'ткань': 2},
            'антисептик': {'лекарство': 1, 'вода': 1, 'металлолом': 1},
            'ловушка': {'палки': 3, 'ткань': 1, 'камень': 1},
            'спальник': {'ткань': 5}, # Заменено: мешок -> спальник
            'аптечка': {'бинт': 2, 'антисептик': 1, 'лекарство': 1},
            'фонарь': {'стекло': 1, 'металлолом': 2, 'батарейки': 2},
            # Убрано: 'самодельный компас': {'магнит': 1, 'металлолом': 2}
        }
        recipe = craft_options[item_to_craft]
        # Проверка достаточности ресурсов для указанного количества
        can_craft = all(self.inventory.get(ingredient, 0) >= amount * req_amount for ingredient, req_amount in recipe.items())
        if can_craft:
            # Удаление ресурсов
            for ingredient, req_amount in recipe.items():
                self.remove_item(ingredient, amount * req_amount)
            # Добавление созданного предмета
            self.add_item(item_to_craft, amount) # add_item теперь сам добавляет прочность
            Game.add_log(f"{Fore.GREEN}Вы создали {amount} шт. {item_to_craft.capitalize()}!")
            self.pass_time(30 * amount) # Время проходит пропорционально количеству
        else:
            Game.add_log(f"{Fore.RED}У вас недостаточно ресурсов для создания {amount} шт. {item_to_craft}.")
    # --- КОНЕЦ ИЗМЕНЕНИЯ ---
    def build_shelter_menu(self):
        Game.game_instance.display_status()
        print(f"\n{Fore.YELLOW}{Style.BRIGHT}--- СТРОИТЕЛЬСТВО УБЕЖИЩА ---")
        if self.shelter_level == 0:
            print(f"{Fore.WHITE}У вас нет убежища. Вы можете построить простое укрытие.")
            print("1. Построить убежище (требуется: 10 бревен, 5 ткани)")
            print("2. Отмена")
            choice = input("Ваш выбор: ")
            if choice == '1':
                self.build_shelter()
        elif self.shelter_level == 1:
            print(f"{Fore.WHITE}У вас есть простое убежище. Вы можете его улучшить.")
            print("1. Улучшить убежище (требуется: 15 бревен, 10 железа)")
            print("2. Отмена")
            choice = input("Ваш выбор: ")
            if choice == '1':
                self.upgrade_shelter()
        elif self.shelter_level == 2:
            print(f"{Fore.GREEN}Ваше убежище полностью улучшено!")
        self.pass_time(10)
    def build_shelter(self):
        if self.inventory.get('бревно', 0) >= 10 and self.inventory.get('ткань', 0) >= 5:
            self.remove_item('бревно', 10)
            self.remove_item('ткань', 5)
            self.shelter_level = 1
            self.currentLocation = 'убежище'
            Game.game_instance.config['locations']['убежище'] = {'description': 'Ваше убежище. Здесь тепло и сухо. Это ваш дом.', 'connections': ['лес']}
            Game.add_log(f"{Fore.GREEN}Вы построили убежище! Теперь вы можете отдыхать в безопасности.")
            self.pass_time(60)
        else:
            Game.add_log(f"{Fore.RED}Не хватает ресурсов для строительства.")
    def upgrade_shelter(self):
        if self.shelter_level == 1 and self.inventory.get('бревно', 0) >= 15 and self.inventory.get('железо', 0) >= 10:
            self.remove_item('бревно', 15)
            self.remove_item('железо', 10)
            self.shelter_level = 2
            Game.add_log(f"{Fore.GREEN}Вы успешно улучшили убежище! Оно стало более прочным и надежным.")
            self.pass_time(90)
        else:
            Game.add_log(f"{Fore.RED}Не хватает ресурсов для улучшения.")
    def manage_shelter_inventory(self):
        if self.shelter_level == 0:
            Game.add_log(f"{Fore.RED}У вас нет убежища для хранения вещей.")
            return
        Game.game_instance.display_status()
        print(f"\n{Fore.YELLOW}{Style.BRIGHT}--- ИНВЕНТАРЬ УБЕЖИЩА ---")
        if not self.shelter_inventory:
            print(f"{Fore.WHITE}Убежище пусто.")
        else:
            for item, count in self.shelter_inventory.items():
                print(f"- {item.capitalize()}: {count} шт.")
        print(f"\n{Fore.CYAN}1. Положить предмет")
        print("2. Взять предмет")
        print("3. Отмена")
        choice = input("Ваш выбор: ")
        if choice == '1':
            item_to_move = input("Какой предмет положить? ")
            if self.remove_item(item_to_move):
                self.add_item_to_shelter(item_to_move)
                Game.add_log(f"{Fore.GREEN}Вы положили {item_to_move} в убежище.")
            else:
                Game.add_log(f"{Fore.RED}У вас нет такого предмета.")
        elif choice == '2':
            item_to_move = input("Какой предмет взять? ")
            if self.remove_item_from_shelter(item_to_move):
                self.add_item(item_to_move)
                Game.add_log(f"{Fore.GREEN}Вы взяли {item_to_move} из убежища.")
            else:
                Game.add_log(f"{Fore.RED}В убежище нет такого предмета.")
        elif choice == '3':
            return
        else:
            Game.add_log(f"{Fore.RED}Неверный выбор.")
        self.pass_time(5)
    def add_item_to_shelter(self, item, amount=1):
        if item in self.shelter_inventory:
            self.shelter_inventory[item] += amount
        else:
            self.shelter_inventory[item] = amount
    def remove_item_from_shelter(self, item, amount=1):
        if item in self.shelter_inventory and self.shelter_inventory[item] >= amount:
            self.shelter_inventory[item] -= amount
            if self.shelter_inventory[item] == 0:
                del self.shelter_inventory[item]
            return True
        return False
    # --- ДОБАВЛЕНО ---
    def check_companion_task_completion(self):
        """Проверяет, завершено ли задание спутника, и обрабатывает результаты."""
        if self.companion_task and self.time >= self.companion_task['end_time']:
            task_type = self.companion_task['type']
            trust_bonus = self.companion['trust'] / 100 if self.companion else 0
            found_items = []
            # Логика поиска предметов
            if task_type == 'еда':
                loot_pool = ['сухпай', 'консервы', 'ягоды', 'грибы']
                if random.random() < 0.5 + trust_bonus:
                    item_found = random.choice(loot_pool)
                    amount_found = random.randint(1, 2)
                    self.add_item_to_companion_inventory(item_found, amount_found)
                    found_items.append(f"{amount_found} шт. {item_found}")
            elif task_type == 'вода':
                loot_pool = ['грязная вода', 'вода']
                if random.random() < 0.6 + trust_bonus:
                    item_found = random.choice(loot_pool)
                    amount_found = random.randint(1, 3)
                    self.add_item_to_companion_inventory(item_found, amount_found)
                    found_items.append(f"{amount_found} шт. {item_found}")
            elif task_type == 'материалы':
                loot_pool = ['палки', 'камень', 'ткань', 'металлолом']
                if random.random() < 0.4 + trust_bonus:
                    item_found = random.choice(loot_pool)
                    amount_found = random.randint(1, 4)
                    self.add_item_to_companion_inventory(item_found, amount_found)
                    found_items.append(f"{amount_found} шт. {item_found}")
            # Вывод результата
            if found_items:
                Game.add_log(f"{Fore.GREEN}{self.companion['name']} вернулся с задания '{task_type}' и принес: {', '.join(found_items)}.")
                if self.companion:
                    self.companion['trust'] = min(100, self.companion['trust'] + 5)
            else:
                Game.add_log(f"{Fore.YELLOW}{self.companion['name']} вернулся с задания '{task_type}' с пустыми руками. 'Ничего не нашел,' - говорит он.")
                if self.companion:
                    self.companion['trust'] = max(0, self.companion['trust'] - 5)
            # Сброс задания
            self.companion_task = None
    # --- КОНЕЦ ДОБАВЛЕНИЯ ---
class Game:
    game_instance = None
    log_messages = []
    def __init__(self):
        self.player = Player()
        self.config = {
            'locations': {
                'лес': {'description': 'Вокруг вас густой лес. Здесь можно найти палки, ягоды и грибы.', 'connections': ['город', 'река', 'заброшенная деревня']},
                'город': {'description': 'Разрушенный город. Опасное место, но здесь можно найти полезные вещи.', 'connections': ['лес', 'заброшенная деревня', 'шахта']},
                'река': {'description': 'Широкая река. Здесь можно набрать воды и попробовать поймать рыбу.', 'connections': ['лес']},
                'заброшенная деревня': {'description': 'Остатки небольшой деревни. Здесь можно поискать припасы.', 'connections': ['лес', 'город']},
                'шахта': {'description': 'Старая заброшенная шахта. Здесь много опасностей, но можно найти железо и уголь.', 'connections': ['город']},
                'убежище': {'description': 'Ваше убежище. Здесь тепло и сухо. Это ваш дом.', 'connections': ['лес']} # Будет добавлено динамически
            }
        }
        self.location_resources = {
            'лес': ['палки', 'ягоды', 'грибы', 'ткань', 'вода', 'ткань', 'камень'],
            'город': ['металлолом', 'ткань', 'консервы', 'вода', 'ткань', 'запчасти', 'нож', 'стекло', 'батарейки'],
            'река': ['вода', 'вода', 'грязная вода', 'рыба', 'камень'],
            'заброшенная деревня': ['ткань', 'консервы', 'сухпай', 'ткань', 'вода', 'палки', 'камень'],
            'шахта': ['железо', 'уголь', 'металлолом', 'магнит']
        }        
        self.weapon_damage = {
            'нож': 10,
            'топор': 15,
            'самодельный топор': 12,
            'самодельное копье': 20
        }
        self.journal_pool = [
            '21.05.2025. Взрывы не прекращались всю ночь. Мы ушли в лес, и это было нашим лучшим решением. Я видел, как небо горело...',
            '03.06.2025. Запасы кончаются. Мы нашли старую консервную банку и разделили ее на троих. Этого не хватит надолго.',
            '12.06.2025. Моя семья исчезла. Мне кажется, я слышал их крики. Я вернусь, когда смогу. Обещаю. ',
            '19.06.2025. Мы нашли заброшенный бункер. Внутри пусто, но стены говорят о том, что люди здесь были недавно. Нам надо идти дальше...',
            '25.06.2025. Я нашел собаку. Она была ранена, но я вылечил ее. Она моя единственная надежда на выживание. Мы теперь одна семья. '
        ]
        Game.game_instance = self
    def display_status(self):
        os.system('cls' if os.name == 'nt' else 'clear')
        # Общий статус
        print(f"{Style.BRIGHT}{Fore.YELLOW}--- СОСТОЯНИЕ ---")
        print(f"{Fore.GREEN}Здоровье: {self.progress_bar(self.player.health, 100, Fore.GREEN)} {int(self.player.health)}%")
        print(f"{Fore.RED}Голод: {self.progress_bar(self.player.hunger, 100, Fore.RED)} {int(self.player.hunger)}%")
        print(f"{Fore.BLUE}Жажда: {self.progress_bar(self.player.thirst, 100, Fore.BLUE)} {int(self.player.thirst)}%")
        print(f"{Fore.YELLOW}Усталость: {self.progress_bar(self.player.fatigue, 100, Fore.YELLOW)} {int(self.player.fatigue)}%")
        print(f"{Fore.MAGENTA}Время: {self.player.time.strftime('%H:%M %d-%m-%Y')}")
        print(f"{Fore.CYAN}Локация: {self.player.currentLocation.capitalize()}")
        if self.player.companion:
            print(f"{Fore.CYAN}Спутник: {self.player.companion['name'].capitalize()} ({self.player.companion['health']}% здоровья)")
        # Сообщения лога
        print(f"\n{Style.BRIGHT}{Fore.YELLOW}--- ЛОГ ---")
        for msg in self.log_messages[-8:]: # Отображаем 8 последних сообщений
            print(msg)
        print("\n" + "-"*40)
        self.log_messages = []
    def progress_bar(self, value, total, color=Fore.WHITE, length=20):
        filled_length = int(length * value // total)
        bar = '█' * filled_length + '-' * (length - filled_length)
        return f"{color}{bar}{Style.RESET_ALL}"
    @staticmethod
    def add_log(message):
        Game.game_instance.log_messages.append(message)
    def start_game(self):
        if os.path.exists('save.dat'):
            with open('save.dat', 'rb') as f:
                self.player = pickle.load(f)
            print(f"{Fore.GREEN}{Style.BRIGHT}С возвращением! Загружаю ваше сохранение...")
            input("Нажмите Enter, чтобы продолжить...")
        else:
            print(f"{Fore.GREEN}{Style.BRIGHT}Добро пожаловать в игру 'Постапокалипсис'!")
            print("Вы один из немногих, кто выжил после глобальной катастрофы. Ваша цель - выжить как можно дольше.")
            input("Нажмите Enter, чтобы начать...")
        while self.player.check_stats():
            self.display_status()
            print(f"\n{Style.BRIGHT}{Fore.YELLOW}--- ДЕЙСТВИЯ ---")
            actions = ["Исследование местности", "Инвентарь", "Использовать предмет", "Сон", "Перемещение", "Костер", "Крафт", "Рыбалка (на реке)", "Рубка деревьев (в лесу)", "Убежище", "Управление спутником", "Дневник", "Сохранить игру", "Загрузить игру", "Выход"]
            for i, action in enumerate(actions, 1):
                print(f"{i}. {action}")
            choice = input("\nВаш выбор: ").strip()
            action_map = {
                '1': self.player.explore,
                '2': self.player.show_inventory,
                '3': self.player.use_item_menu,
                '4': self.player.sleep,
                '5': self.player.change_location,
                '6': self.player.bonfire_menu,
                '7': self.player.craft_menu,
                '8': self.player.fish,
                '9': self.player.chop_wood,
                '10': self.player.build_shelter_menu,
                '11': self.player.manage_companion,
                '12': self.player.read_journal,
                '13': self.save_game,
                '14': self.load_game,
                '15': self.exit_game
            }
            if choice in action_map:
                action_map[choice]()
                input("\nНажмите Enter, чтобы продолжить.")
            else:
                Game.add_log(f"{Fore.RED}Неверный ввод. Пожалуйста, введите номер действия.")
        print(f"{Fore.RED}{Style.BRIGHT}Вы не смогли выжить. Игра окончена.")
    def exit_game(self):
        confirm = input(f"{Fore.YELLOW}Вы уверены, что хотите выйти? (да/нет) ").lower()
        if confirm == 'да':
            self.save_game() # Автосохранение
            print(f"{Fore.GREEN}{Style.BRIGHT}Игра сохранена. До встречи!")
            exit()
    def save_game(self):
        with open('save.dat', 'wb') as f:
            pickle.dump(self.player, f)
        Game.add_log(f"{Fore.GREEN}Игра сохранена.")
    def load_game(self):
        if os.path.exists('save.dat'):
            with open('save.dat', 'rb') as f:
                self.player = pickle.load(f)
            Game.add_log(f"{Fore.GREEN}Игра загружена.")
        else:
            Game.add_log(f"{Fore.RED}Файл сохранения не найден.")
if __name__ == "__main__":
    game = Game()
    game.start_game()