<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Document</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css">
</head>
<body>
<?php
  include("indudes/conect/conection.php");
if(isset($_POST['submit'])){
    $fName = $_POST['First_name'];
    $lName = $_POST['last_name'];
    $gender = $_POST['gender'];
    $fphone = $_POST['phone_number'];

    // File upload handling
    $target_dir = "uploads/";
    if (!is_dir($target_dir)) {
        mkdir($target_dir, 0777, true);
    }

    $image_path = "";
    if(isset($_FILES['image']) && $_FILES['image']['error'] == 0){
        $image_name = basename($_FILES['image']['name']);
        $target_file = $target_dir . $image_name;

        if(move_uploaded_file($_FILES['image']['tmp_name'], $target_file)){
            $image_path = $target_file;
        } else {
            echo "Failed to upload image.";
        }
    }

    $create = "INSERT INTO tbl_students(f_name, l_name, gender, f_phone, image_path) VALUES('$fName', '$lName', '$gender', '$fphone', '$image_path')";
    $query = mysqli_query($conn, $create);

    if($query == true){
        echo "Data Inserted successfully!";
    } else {
        echo "Error: " . mysqli_error($conn);
    }
}
?>

<form method="POST" enctype="multipart/form-data">
    <div class="container">
        <h3 class="mt-5 mb-5">Form</h3>
        <div class="row">
            <div class="col-md-6">
                <input type="text" class="form-control" placeholder="First Name" name="First_name" required>
            </div>
            <div class="col-md-6">
                <input type="text" class="form-control" placeholder="Last Name" name="last_name" required>
            </div>
        </div>
        <div class="row mt-3">
            <div class="col-md-6">
                <input type="text" class="form-control" placeholder="Username" name="username">
            </div>
            <div class="col-md-6">
                <input type="password" class="form-control" placeholder="Password" name="pass">
            </div>
        </div>
        <div class="row mt-3">
            <div class="col-md-6">
                <input type="text" class="form-control" placeholder="Phone Number" name="phone_number" required>
            </div>
            <div class="col-md-6">
                <input type="text" class="form-control" placeholder="Gender" name="gender" required>
            </div>
        </div>
        <div class="row mt-3">
            <div class="col-md-12">
                <label>Upload Image:</label>
                <input type="file" class="form-control" name="image">
            </div>
        </div>
        <div class="row mt-3">
            <div class="col-md-12">
                <button name="submit" class="btn btn-primary">Submit</button>
            </div>
        </div>
    </div>
</form>
</body>
</html>
