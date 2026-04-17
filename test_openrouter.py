# Тест OpenRouter провайдера

from rusadmin.providers.openrouter import OpenRouterProvider, list_free_models
from rusadmin.providers.factory import create_provider
from rusadmin.core.config import RusAdminConfig

print("=== Тест OpenRouter Provider ===\n")

print("Доступные бесплатные модели:")
for i, (model, desc) in enumerate(list_free_models().items(), 1):
    print(f"{i}. {model}")
    print(f"   {desc}")
    print()

# Только если есть ключ
api_key = input("\nВведите API ключ OpenRouter (или Enter для пропуска): ").strip()

if api_key:
    print("\nТестирование запроса...")
    config = RusAdminConfig(
        provider='openrouter',
        api_key=api_key,
        model='google/gemma-2-9b-it:free'
    )
    
    try:
        provider = create_provider(config)
        result = provider.generate("как посмотреть свободное место на диске в Linux?", {})
        
        print("\n--- Результат ---")
        print(f"Ответ: {result.get('explanation', 'Нет ответа')[:200]}...")
        print(f"\nКоманда: {result.get('command', 'Нет команды')}")
        print(f"Код: {result.get('code', 'Нет кода')}")
    except Exception as e:
        print(f"Ошибка: {e}")
else:
    print("Пропускаем тест - ключ не указан")
    print("\nПолучить ключ: https://openrouter.ai/keys")
    print("Рекомендуемая модель для начала: google/gemma-2-9b-it:free")
