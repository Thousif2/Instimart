-- Insert initial admin user (password: admin123)
INSERT INTO users (username, email, password_hash, role) VALUES 
('admin', 'admin1@gmail.com', 'scrypt:32768:8:1$8oAIekj8gJ6bHzvf$3e18de21b34c90acd99d03267b9358f0d90f660c89a5ab3f0051b03dcfe78e8d4f04e7a55107197d244765716a04987e25be780f81c62c92a992f0244feb3467', 'admin');

-- Insert sample vendor
INSERT INTO users (username, email, password_hash, role) VALUES 
('thousif2', 'thousif2@gmail.com', 'scrypt:32768:8:1$8oAIekj8gJ6bHzvf$3e18de21b34c90acd99d03267b9358f0d90f660c89a5ab3f0051b03dcfe78e8d4f04e7a55107197d244765716a04987e25be780f81c62c92a992f0244feb3467', 'vendor');

-- Insert sample customer
INSERT INTO users (username, email, password_hash, role) VALUES 
('thousif1', 'thousif1@gmail.com', 'scrypt:32768:8:1$8oAIekj8gJ6bHzvf$3e18de21b34c90acd99d03267b9358f0d90f660c89a5ab3f0051b03dcfe78e8d4f04e7a55107197d244765716a04987e25be780f81c62c92a992f0244feb3467', 'customer');

-- Insert sample products
INSERT INTO products (name, description, price, quantity, vendor_id) VALUES
('Laptop', 'High-performance laptop with 16GB RAM', 999.99, 10, 2),
('Smartphone', 'Latest smartphone with 5G capability', 699.99, 20, 2),
('Headphones', 'Wireless noise-cancelling headphones', 199.99, 15, 2),
('Tablet', '10-inch tablet with stylus support', 499.99, 8, 2),
('Smartwatch', 'Fitness tracking smartwatch', 249.99, 12, 2);