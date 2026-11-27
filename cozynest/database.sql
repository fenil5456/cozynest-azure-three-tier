-- CozyNest database schema + sample data (run in Azure SQL Query editor)

CREATE TABLE Products (
    ProductId   INT IDENTITY(1,1) PRIMARY KEY,
    Name        NVARCHAR(150)  NOT NULL,
    Category    NVARCHAR(60)   NOT NULL,
    Description NVARCHAR(500)  NULL,
    Price       DECIMAL(10,2)  NOT NULL,
    ImageFile   NVARCHAR(100)  NOT NULL,
    Stock       INT            NOT NULL DEFAULT 0
);

CREATE TABLE Orders (
    OrderId      INT IDENTITY(1001,1) PRIMARY KEY,
    OrderRef     NVARCHAR(30)  NOT NULL,
    CustomerName NVARCHAR(120) NOT NULL,
    Email        NVARCHAR(150) NOT NULL,
    Address      NVARCHAR(400) NOT NULL,
    TotalAmount  DECIMAL(10,2) NOT NULL,
    ProcessedBy  NVARCHAR(60)  NULL,
    CreatedAt    DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME()
);

CREATE TABLE OrderItems (
    OrderItemId INT IDENTITY(1,1) PRIMARY KEY,
    OrderId     INT NOT NULL REFERENCES Orders(OrderId),
    ProductId   INT NOT NULL REFERENCES Products(ProductId),
    Quantity    INT NOT NULL,
    UnitPrice   DECIMAL(10,2) NOT NULL
);

INSERT INTO Products (Name, Category, Description, Price, ImageFile, Stock) VALUES
(N'Boho Macrame Wall Hanging', N'Wall Art',
 N'Hand-knotted cotton macrame that adds a soft, earthy texture to any bare wall.',
 1299, N'product-01.png', 25),
(N'Abstract Canvas Painting', N'Wall Art',
 N'Large 24x36 inch canvas in calming sage, sand and terracotta tones.',
 2499, N'product-02.png', 12),
(N'Rattan Pendant Lamp', N'Lighting',
 N'Woven rattan shade that casts warm, patterned light across your living room.',
 3199, N'product-03.png', 9),
(N'Warm Glow Table Lamp', N'Lighting',
 N'Ceramic base table lamp with a linen shade - ideal for bedside tables.',
 1899, N'product-04.png', 18),
(N'Velvet Cushion Cover Set (2)', N'Cushions & Throws',
 N'Super-soft velvet covers, 16x16 inch, concealed zip, machine washable.',
 799, N'product-05.png', 40),
(N'Chunky Knit Throw Blanket', N'Cushions & Throws',
 N'Oversized chunky knit throw to keep your sofa corner cozy all winter.',
 1599, N'product-06.png', 22),
(N'Ceramic Vase - Matte Sage', N'Vases & Planters',
 N'Minimal matte-finish ceramic vase, perfect for dried pampas or fresh flowers.',
 999, N'product-07.png', 30),
(N'Terracotta Planter Set (3)', N'Vases & Planters',
 N'Three hand-finished terracotta planters in graduated sizes with drainage holes.',
 1199, N'product-08.png', 35),
(N'Jute Round Rug', N'Rugs',
 N'4-foot natural jute rug with braided edge - durable and beautifully textured.',
 2799, N'product-09.png', 14),
(N'Wooden Wall Clock', N'Wall Art',
 N'Silent-sweep quartz clock in sheesham wood with a matte black frame.',
 1499, N'product-10.png', 20);

SELECT COUNT(*) AS TotalProducts FROM Products;
