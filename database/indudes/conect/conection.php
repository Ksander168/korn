
<?php
// CRUD // C=Create, R=Read, U=Update, D=Delete

$servername = "localhost";
$username = "root";
$password = "";
$dbName = "it010b";

// Create connection
$conn = mysqli_connect($servername, $username, $password, $dbName);

// Check connection
if ($conn == false) {
    die("Connection failed: " . mysqli_connect_error());
}
    echo "Secescc 100%";
?>