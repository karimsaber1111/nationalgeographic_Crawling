<?php
// Load the JSON file content
$jsonData = file_get_contents('items.json');

// Decode JSON into an associative array
$data = json_decode($jsonData, true);

// Count how many pages were crawled
$totalPages = count($data);
?>
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Crawled Data</title>
    <style>
        table {
            border-collapse: collapse;
            width: 100%;
        }
        table, th, td {
            border: 1px solid #ccc;
        }
        th, td {
            padding: 8px;
            text-align: left;
        }
        th {
            background-color: #f2f2f2;
        }
    </style>
</head>
<body>

<h1>Crawled Pages: <?php echo $totalPages; ?></h1>

<table>
    <tr>
        <th>Title</th>
        <th>Category</th>
        <th>URL</th>
        <th>Keywords</th>
    </tr>

<?php
// Loop through each scraped page and display it
foreach ($data as $item) {
    echo "<tr>";
    echo "<td>" . htmlspecialchars($item['title'] ?? '', ENT_QUOTES, 'UTF-8') . "</td>";
    echo "<td>" . htmlspecialchars($item['category'] ?? '', ENT_QUOTES, 'UTF-8') . "</td>";
    echo "<td><a href='" . htmlspecialchars($item['page_url'] ?? '', ENT_QUOTES, 'UTF-8') . "' target='_blank'>Link</a></td>";
    echo "<td>" . htmlspecialchars(implode(', ', $item['keywords'] ?? []), ENT_QUOTES, 'UTF-8') . "</td>";
    echo "</tr>";
}
?>

</table>

</body>
</html>
