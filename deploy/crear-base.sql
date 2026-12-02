-- MariaDB para el SGR. Ejecutar en la EC2 como root del sistema:
--   sudo mysql < deploy/crear-base.sql
--
-- phpMyAdmin NO usa el usuario root de MariaDB. En Amazon Linux 2, root
-- autentica por socket de Unix (`sudo mysql`) y el navegador no puede
-- reutilizar esa sesión. Entra con sgr_user y la misma clave que DB_PASSWORD.
--
-- Reemplaza CLAVE_DE_LA_BASE por la contraseña real antes de ejecutar.

CREATE DATABASE IF NOT EXISTS sgr_laserena CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- localhost = socket; 127.0.0.1 = TCP (Django y phpMyAdmin).
GRANT ALL PRIVILEGES ON sgr_laserena.* TO 'sgr_user'@'localhost' IDENTIFIED BY 'CLAVE_DE_LA_BASE';
GRANT ALL PRIVILEGES ON sgr_laserena.* TO 'sgr_user'@'127.0.0.1' IDENTIFIED BY 'CLAVE_DE_LA_BASE';
FLUSH PRIVILEGES;
