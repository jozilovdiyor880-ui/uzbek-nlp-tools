"""Loanwords whose Cyrillic spelling cannot be worked out from the Latin one.

Each line is "latin cyrillic". To add a word, add a line; the tests check that
the Cyrillic form converts back to the same Latin form.

A final ь is dropped before a suffix: aprel -> апрель, aprelda -> апрелда.
"""

# Stems that match with any continuation: aksiya, aksiyador, aksiyalarimiz.
STEMS = """
abzats абзац
adyutant адъютант
aksioner акционер
aksiya акция
albom альбом
alpin альпин
aprel апрель
asfalt асфальт
atelye ателье
auksion аукцион
avtomobil автомобиль
balzam бальзам
batalyon батальон
bulyon бульон
dekabr декабрь
distansi дистанци
dizel дизель
dotsent доцент
fakultet факультет
feldsher фельдшер
fevral февраль
film фильм
filtr фильтр
fraksiya фракция
fransiya франция
fransuz француз
funksi функци
gastrol гастроль
infeksi инфекци
inspeksi инспекци
instansi инстанци
intervyu интервью
iyul июль
iyun июнь
kabel кабель
kalkulyator калькулятор
kalsiy кальций
karusel карусель
kolleksi коллекци
kompetensi компетенци
kompyuter компьютер
konferensi конференци
konsentr концентр
konsepsi концепци
konsern концерн
konsert концерт
konstruksi конструкци
konsult консульт
konvensiya конвенция
konyak коньяк
korrupsi коррупци
kultur культур
kvars кварц
kvitansiya квитанция
leksiya лекция
litsenzi лицензи
litsey лицей
mebel мебель
medal медаль
medalyon медальон
meditsina медицина
model модель
modelyer модельер
motel мотель
multfilm мультфильм
noyabr ноябрь
obyekt объект
ofitser офицер
oktabr октябрь
palto пальто
panel панель
parol пароль
patsiyent пациент
pavilyon павильон
pitsa пицца
pochtalyon почтальон
potensial потенциал
premyer премьер
prinsip принцип
protsent процент
protsess процесс
provinsiya провинция
proyeksi проекци
pyesa пьеса
reaksi реакци
redaksi редакци
retsenzi рецензи
retsept рецепт
rezidensiya резиденция
sanksiya санкция
seksiya секция
sekretar секретарь
sellyuloza целлюлоза
sement цемент
sentabr сентябрь
sentner центнер
sentr центр
senzura цензура
shampun шампунь
shnitsel шницель
shprits шприц
shveysariya швейцария
siklon циклон
silindr цилиндр
sirkul циркуль
sitata цитата
sitrus цитрус
sivilizatsiya цивилизация
sotsial социал
sotsiolog социолог
spetsifik специфик
ssenariy сценарий
stansiya станция
subyekt субъект
syezd съезд
tendensiya тенденция
tunnel туннель
ultra ультра
yanvar январь
"""

# Short words that other words begin with (sirk/sirka, rol/rolik). They match
# only alone or before a grammatical suffix.
SHORT_WORDS = """
pult пульт
rol роль
sent цент
sex цех
sikl цикл
sink цинк
sirk цирк
volt вольт
"""


def _parse(table: str) -> dict:
    return dict(line.split() for line in table.strip().splitlines())


STEMS = _parse(STEMS)
SHORT_WORDS = _parse(SHORT_WORDS)
