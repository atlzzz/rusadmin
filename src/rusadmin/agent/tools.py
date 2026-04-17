"""Инструменты и проверки для российской IT-инфраструктуры."""

import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class CheckResult:
    """Результат проверки."""
    success: bool
    message: str
    details: Dict[str, Any] = None
    remediation: Optional[str] = None
    severity: str = "info"  # info, warning, error
    
    def __post_init__(self):
        if self.details is None:
            self.details = {}


class InfrastructureChecker(ABC):
    """Базовый класс для проверок инфраструктуры."""
    
    name: str = "base"
    description: str = "Базовая проверка"
    
    @abstractmethod
    def check(self, context: Dict[str, Any]) -> CheckResult:
        """Выполнить проверку."""
        pass
    
    def is_available(self) -> bool:
        """Доступна ли эта проверка в системе?"""
        return True
    
    def run_command(self, cmd: str, timeout: int = 30) -> Tuple[int, str, str]:
        """Выполнить системную команду."""
        try:
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return -1, "", "Timeout"
        except Exception as e:
            return -1, "", str(e)


class CryptoProChecker(InfrastructureChecker):
    """Проверка установки и работы КриптоПро."""
    
    name = "cryptopro"
    description = "КриптоПро CSP"
    
    def check(self, context: Dict[str, Any]) -> CheckResult:
        """Проверить КриптоПро."""
        checks = []
        
        # Проверка установки
        code, out, err = self.run_command("which certmgr 2>/dev/null || where certmgr 2>NUL")
        if code != 0:
            return CheckResult(
                success=False,
                message="КриптоПро не установлен (certmgr не найден)",
                remediation="Установите КриптоПро CSP: https://cryptopro.ru/",
                severity="error"
            )
        
        checks.append("certmgr найден")
        
        # Проверка лицензии
        code, out, err = self.run_command("cpconfig -license 2>1 || csptest -keyset -verifycontext 2>1")
        license_ok = "license" in out.lower() or "expires" in out.lower() or "срок" in out.lower()
        
        if not license_ok:
            return CheckResult(
                success=False,
                message="Лиценция КриптоПро не активна или скоро истечёт",
                details={"output": out},
                remediation="Активируйте лицензию через cpconfig -license",
                severity="warning"
            )
        
        # Проверка контейнеров
        code, out, err = self.run_command("certmgr -list 2>/dev/null")
        container_count = out.count("Container")
        
        return CheckResult(
            success=True,
            message=f"КриптоПро работает нормально ({container_count} контейнеров)",
            details={
                "containers": container_count,
                "license": "active",
                "version": self._get_version(),
            }
        )
    
    def _get_version(self) -> str:
        """Получить версию."""
        _, out, _ = self.run_command("csptest -keyset -verifycontext 2>1 | head -5")
        for line in out.split('\n'):
            if 'version' in line.lower() or 'версия' in line.lower():
                return line.strip()
        return "unknown"


class AstraLinuxChecker(InfrastructureChecker):
    """Проверка Astra Linux."""
    
    name = "astra_linux"
    description = "Astra Linux"
    
    def check(self, context: Dict[str, Any]) -> CheckResult:
        """Проверить Astra Linux."""
        # Проверка что это Astra
        code, out, err = self.run_command("astra-version 2>/dev/null || cat /etc/astra-release 2>/dev/null")
        if code != 0:
            return CheckResult(
                success=False,
                message="Это не Astra Linux",
                severity="info"
            )
        
        version = out.strip()
        
        # Проверка режима ЗПС
        code, out, _ = self.run_command("pm-is-supported --in-zps 2>/dev/null && echo 'ZPS' || echo 'NO'")
        in_zps = out.strip() == 'ZPS'
        
        # Проверка МРД
        code, out, _ = self.run_command("cat /proc/ostree 2>/dev/null || echo 'no'")
        has_mrd = "mandatory" in out.lower()
        
        issues = []
        if in_zps:
            issues.append("Система в режиме ЗПС — многие изменения запрещены")
        if has_mrd:
            issues.append("Активно МРД — проверьте права доступа")
        
        return CheckResult(
            success=True,
            message=f"Astra Linux {version}",
            details={
                "version": version,
                "zps_mode": in_zps,
                "mrd_active": has_mrd,
            },
            remediation="; ".join(issues) if issues else None,
            severity="warning" if issues else "info"
        )


class YandexCloudChecker(InfrastructureChecker):
    """Проверка Yandex Cloud CLI."""
    
    name = "yandex_cloud"
    description = "Yandex Cloud"
    
    def check(self, context: Dict[str, Any]) -> CheckResult:
        """Проверить yc."""
        # Проверка yc
        code, out, err = self.run_command("yc --version 2>1 || which yc 2>1")
        if code != 0:
            return CheckResult(
                success=False,
                message="YC CLI не установлен",
                remediation="Установите: curl -sSL https://storage.yandexcloud.net/yandexcloud-yc/install.sh | bash",
                severity="error"
            )
        
        version = out.strip()
        
        # Проверка конфигурации
        code, out, _ = self.run_command("yc config list 2>/dev/null")
        config_ok = code == 0 and "token" in out.lower()
        
        # Проверка подключения
        code, out, _ = self.run_command("yc compute disk list --limit 1 2>1")
        connected = code == 0
        
        if not config_ok:
            return CheckResult(
                success=False,
                message=f"YC {version} — не настроен",
                details={"version": version},
                remediation="yc init — для настройки",
                severity="warning"
            )
        
        if not connected:
            return CheckResult(
                success=False,
                message=f"YC {version} — нет связи с облаком",
                details={"version": version},
                remediation="Проверьте интернет и токен: yc config list",
                severity="error"
            )
        
        return CheckResult(
            success=True,
            message=f"Yandex Cloud подключён ({version})",
            details={"version": version, "connected": True}
        )


class PostgresProChecker(InfrastructureChecker):
    """Проверка PostgresPro."""
    
    name = "postgrespro"
    description = "PostgresPro"
    
    def check(self, context: Dict[str, Any]) -> CheckResult:
        """Проверить PostgresPro."""
        # Ищем psql
        paths = [
            "/opt/postgrespro/1c-16/bin/psql",
            "/opt/postgrespro/1c-14/bin/psql", 
            "/opt/postgrespro/16/bin/psql",
            "/opt/postgrespro/14/bin/psql",
            "/usr/bin/psql",
        ]
        psql_path = None
        for path in paths:
            if Path(path).exists():
                psql_path = path
                break
        
        if not psql_path:
            # Пробуем найти в PATH
            code, out, _ = self.run_command("which psql 2>/dev/null")
            if code == 0:
                psql_path = out.strip()
        
        if not psql_path:
            return CheckResult(
                success=False,
                message="PostgresPro не найден",
                remediation="Установите PostgresPro: https://postgrespro.ru/",
                severity="error"
            )
        
        # Проверка версии
        code, out, _ = self.run_command(f'"{psql_path}" --version')
        version = out.strip() if code == 0 else "unknown"
        
        # Проверка сервиса
        code, out, _ = self.run_command("systemctl status postgresql* --no-pager 2>1 | head -10")
        service_running = "active" in out.lower()
        
        return CheckResult(
            success=service_running,
            message=f"PostgresPro {version}",
            details={
                "version": version,
                "path": psql_path,
                "running": service_running,
            },
            remediation="systemctl start postgresql" if not service_running else None,
            severity="warning" if not service_running else "info"
        )


class NginxChecker(InfrastructureChecker):
    """Проверка nginx с ГОСТ."""
    
    name = "nginx"
    description = "Nginx"
    
    def check(self, context: Dict[str, Any]) -> CheckResult:
        """Проверить nginx."""
        code, out, _ = self.run_command("nginx -v 2>1")
        if code != 0:
            return CheckResult(
                success=False,
                message="Nginx не установлен",
                severity="warning"
            )
        
        version = out.strip()
        
        # Проверка наличия ГОСТ
        code, out, _ = self.run_command("nginx -V 2>1 | grep -i gost")
        has_gost = code == 0 and out.strip()
        
        # Проверка конфига
        code, out, _ = self.run_command("nginx -t 2>1")
        config_valid = code == 0
        
        details = {
            "version": version,
            "gost_support": bool(has_gost),
            "config_valid": config_valid,
        }
        
        if has_gost:
            return CheckResult(
                success=config_valid,
                message=f"Nginx с ГОСТ ({version})",
                details=details,
                remediation="nginx -t — проверьте конфиг" if not config_valid else None
            )
        else:
            return CheckResult(
                success=False,
                message=f"Nginx без ГОСТ ({version})",
                details=details,
                remediation="Установите КриптоПро и пересоберите nginx с GOST",
                severity="warning"
            )


class SystemChecker(InfrastructureChecker):
    """Базовая проверка системы."""
    
    name = "system"
    description = "Система"
    
    def check(self, context: Dict[str, Any]) -> CheckResult:
        """Базовая проверка."""
        results = {}
        
        # OS
        code, out, _ = self.run_command("uname -a 2>/dev/null || ver")
        results['os'] = out.strip()[:50]
        
        # Диск
        code, out, _ = self.run_command("df -h / 2>/dev/null | tail -1")
        results['disk'] = out.strip()
        
        # Память
        code, out, _ = self.run_command("free -h 2>/dev/null")
        results['memory'] = out.strip()
        
        return CheckResult(
            success=True,
            message=f"Система: {results['os']}",
            details=results
        )


# Реестр доступных проверок
AVAILABLE_CHECKERS = {
    "system": SystemChecker,
    "cryptopro": CryptoProChecker,
    "astra_linux": AstraLinuxChecker,
    "yandex_cloud": YandexCloudChecker,
    "postgrespro": PostgresProChecker,
    "nginx": NginxChecker,
}


def run_checks(
    checkers: Optional[List[str]] = None,
    context: Optional[Dict[str, Any]] = None
) -> Dict[str, CheckResult]:
    """Запустить набор проверок.
    
    Args:
        checkers: Список имён проверок (или None для всех)
        context: Контекст выполнения
        
    Returns:
        Словарь результатов
    """
    if context is None:
        context = {}
    
    if checkers is None:
        checkers = list(AVAILABLE_CHECKERS.keys())
    
    results = {}
    for name in checkers:
        checker_class = AVAILABLE_CHECKERS.get(name)
        if checker_class:
            checker = checker_class()
            if checker.is_available():
                results[name] = checker.check(context)
    
    return results
