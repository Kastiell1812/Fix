import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

const resources = {
  pl: {
    translation: {
      // Navigation
      nav: {
        dashboard: "Panel",
        tasks: "Zadania",
        addTask: "Dodaj zadanie",
        withdrawals: "Wypłaty",
        profile: "Profil",
        admin: "Admin",
        logout: "Wyloguj"
      },
      // Auth
      auth: {
        login: "Zaloguj się",
        register: "Zarejestruj się",
        email: "Email",
        password: "Hasło",
        name: "Imię",
        nickname: "Pseudonim",
        or: "lub",
        continueWithGoogle: "Kontynuuj z Google",
        noAccount: "Nie masz konta?",
        hasAccount: "Masz już konto?",
        invalidCredentials: "Nieprawidłowy email lub hasło"
      },
      // Dashboard
      dashboard: {
        welcome: "Witaj",
        balance: "Twój balans",
        points: "punktów",
        availableTasks: "Dostępne zadania",
        recentSubmissions: "Ostatnie zgłoszenia",
        noTasks: "Brak dostępnych zadań",
        noSubmissions: "Brak zgłoszeń"
      },
      // Tasks
      tasks: {
        complete: "Wykonaj zadanie",
        reward: "Nagroda",
        uploadScreenshot: "Prześlij screenshot",
        submit: "Wyślij zgłoszenie",
        goToTask: "Przejdź do zadania",
        status: {
          pending: "Oczekuje",
          approved: "Zaakceptowane",
          rejected: "Odrzucone"
        },
        platforms: {
          youtube: "YouTube",
          tiktok: "TikTok",
          instagram: "Instagram",
          telegram: "Telegram",
          google_maps: "Google Maps"
        }
      },
      // Withdrawals
      withdrawals: {
        title: "Wypłaty",
        currentBalance: "Aktualny balans",
        requestWithdrawal: "Wypłać środki",
        amount: "Kwota",
        minAmount: "Minimalna wypłata: 20 PLN",
        history: "Historia wypłat",
        noHistory: "Brak historii wypłat",
        status: {
          pending: "W trakcie realizacji",
          completed: "Zrealizowano",
          rejected: "Odrzucono"
        },
        insufficientBalance: "Niewystarczający balans",
        setPayoutFirst: "Najpierw ustaw metodę wypłaty w profilu"
      },
      // Profile
      profile: {
        title: "Profil",
        payoutMethod: "Metoda wypłaty",
        payoutDetails: "Dane do wypłaty",
        save: "Zapisz zmiany",
        methods: {
          blik: "BLIK",
          paypal: "PayPal",
          revolut: "Revolut"
        },
        placeholders: {
          blik: "Numer telefonu do BLIK",
          paypal: "Email PayPal",
          revolut: "Tag Revolut lub numer telefonu"
        }
      },
      // Admin
      admin: {
        dashboard: "Panel administracyjny",
        tasks: "Zarządzanie zadaniami",
        submissions: "Zgłoszenia",
        users: "Użytkownicy",
        withdrawals: "Wypłaty",
        taskRequests: "Zgłoszenia zadań",
        stats: {
          totalUsers: "Użytkownicy",
          activeTasks: "Aktywne zadania",
          pendingSubmissions: "Oczekujące zgłoszenia",
          pendingWithdrawals: "Oczekujące wypłaty",
          pendingTaskRequests: "Nowe zgłoszenia zadań"
        },
        createTask: "Dodaj zadanie",
        editTask: "Edytuj zadanie",
        deleteTask: "Usuń zadanie",
        approve: "Zatwierdź",
        reject: "Odrzuć",
        markCompleted: "Oznacz jako zrealizowane",
        addPoints: "Dodaj punkty",
        removePoints: "Odejmij punkty"
      },
      // Add Task (user submits task)
      addTask: {
        title: "Dodaj swoje zadanie",
        subtitle: "Chcesz promować swoje social media? Dodaj zadanie, a inni użytkownicy je wykonają!"
      },
      // Common
      common: {
        loading: "Ładowanie...",
        error: "Wystąpił błąd",
        success: "Sukces",
        cancel: "Anuluj",
        save: "Zapisz",
        delete: "Usuń",
        edit: "Edytuj",
        back: "Wróć",
        close: "Zamknij"
      },
      // Landing
      landing: {
        hero: "Zarabiaj wykonując proste zadania w social media",
        subtitle: "Polub, obserwuj, komentuj - i zamień to na prawdziwe pieniądze!",
        getStarted: "Rozpocznij zarabianie",
        howItWorks: "Jak to działa?",
        step1: "Zarejestruj się",
        step1Desc: "Stwórz darmowe konto w kilka sekund",
        step2: "Wykonuj zadania",
        step2Desc: "Wybierz zadania i prześlij dowód wykonania",
        step3: "Wypłać pieniądze",
        step3Desc: "Zamień punkty na prawdziwe pieniądze (1 pkt = 1 PLN)"
      }
    }
  },
  ua: {
    translation: {
      // Navigation
      nav: {
        dashboard: "Панель",
        tasks: "Завдання",
        addTask: "Додати завдання",
        withdrawals: "Виведення",
        profile: "Профіль",
        admin: "Адмін",
        logout: "Вийти"
      },
      // Auth
      auth: {
        login: "Увійти",
        register: "Зареєструватися",
        email: "Email",
        password: "Пароль",
        name: "Ім'я",
        nickname: "Нікнейм",
        or: "або",
        continueWithGoogle: "Продовжити з Google",
        noAccount: "Немає акаунту?",
        hasAccount: "Вже є акаунт?",
        invalidCredentials: "Невірний email або пароль"
      },
      // Dashboard
      dashboard: {
        welcome: "Вітаємо",
        balance: "Ваш баланс",
        points: "балів",
        availableTasks: "Доступні завдання",
        recentSubmissions: "Останні заявки",
        noTasks: "Немає доступних завдань",
        noSubmissions: "Немає заявок"
      },
      // Tasks
      tasks: {
        complete: "Виконати завдання",
        reward: "Нагорода",
        uploadScreenshot: "Завантажити скріншот",
        submit: "Надіслати заявку",
        goToTask: "Перейти до завдання",
        status: {
          pending: "Очікує",
          approved: "Схвалено",
          rejected: "Відхилено"
        },
        platforms: {
          youtube: "YouTube",
          tiktok: "TikTok",
          instagram: "Instagram",
          telegram: "Telegram",
          google_maps: "Google Maps"
        }
      },
      // Withdrawals
      withdrawals: {
        title: "Виведення коштів",
        currentBalance: "Поточний баланс",
        requestWithdrawal: "Вивести кошти",
        amount: "Сума",
        minAmount: "Мінімальне виведення: 20 PLN",
        history: "Історія виведень",
        noHistory: "Немає історії виведень",
        status: {
          pending: "В обробці",
          completed: "Виконано",
          rejected: "Відхилено"
        },
        insufficientBalance: "Недостатній баланс",
        setPayoutFirst: "Спочатку встановіть метод виплати в профілі"
      },
      // Profile
      profile: {
        title: "Профіль",
        payoutMethod: "Метод виплати",
        payoutDetails: "Дані для виплати",
        save: "Зберегти зміни",
        methods: {
          blik: "BLIK",
          paypal: "PayPal",
          revolut: "Revolut"
        },
        placeholders: {
          blik: "Номер телефону для BLIK",
          paypal: "Email PayPal",
          revolut: "Тег Revolut або номер телефону"
        }
      },
      // Admin
      admin: {
        dashboard: "Панель адміністратора",
        tasks: "Управління завданнями",
        submissions: "Заявки",
        users: "Користувачі",
        withdrawals: "Виведення",
        taskRequests: "Заявки на завдання",
        stats: {
          totalUsers: "Користувачі",
          activeTasks: "Активні завдання",
          pendingSubmissions: "Очікуючі заявки",
          pendingWithdrawals: "Очікуючі виведення",
          pendingTaskRequests: "Нові заявки на завдання"
        },
        createTask: "Додати завдання",
        editTask: "Редагувати завдання",
        deleteTask: "Видалити завдання",
        approve: "Схвалити",
        reject: "Відхилити",
        markCompleted: "Позначити як виконане",
        addPoints: "Додати бали",
        removePoints: "Зняти бали"
      },
      // Add Task (user submits task)
      addTask: {
        title: "Додати своє завдання",
        subtitle: "Хочете просувати свої соціальні мережі? Додайте завдання, і інші користувачі його виконають!"
      },
      // Common
      common: {
        loading: "Завантаження...",
        error: "Виникла помилка",
        success: "Успіх",
        cancel: "Скасувати",
        save: "Зберегти",
        delete: "Видалити",
        edit: "Редагувати",
        back: "Назад",
        close: "Закрити"
      },
      // Landing
      landing: {
        hero: "Заробляйте виконуючи прості завдання в соціальних мережах",
        subtitle: "Лайкайте, підписуйтесь, коментуйте - і перетворюйте це на реальні гроші!",
        getStarted: "Почати заробляти",
        howItWorks: "Як це працює?",
        step1: "Зареєструйтесь",
        step1Desc: "Створіть безкоштовний акаунт за кілька секунд",
        step2: "Виконуйте завдання",
        step2Desc: "Виберіть завдання та надішліть доказ виконання",
        step3: "Виведіть гроші",
        step3Desc: "Обміняйте бали на реальні гроші (1 бал = 1 PLN)"
      }
    }
  }
};

i18n
  .use(initReactI18next)
  .init({
    resources,
    lng: localStorage.getItem('language') || 'pl',
    fallbackLng: 'pl',
    interpolation: {
      escapeValue: false
    }
  });

export default i18n;
