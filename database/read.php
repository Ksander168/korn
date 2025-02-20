<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Read and Play Music</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css">
</head>
<body>
  <?php
    include("indudes/conect/conection.php");
    $read = "SELECT * FROM tbl_students;";
    $query = mysqli_query($conn, $read) or die("Query Failed: " . mysqli_error($conn));
  ?>
  <div class="container mt-5">
    <h2>Student Records</h2>
    <table class="table table-bordered">
      <thead>
        <tr>
          <th scope="col">#</th>
          <th scope="col">First</th>
          <th scope="col">Last</th>
          <th scope="col">Gender</th>
          <th scope="col">Image</th>
          <th scope="col">Music</th>
        </tr>
      </thead>
      <tbody>
        <?php
          $i = 0;
          while ($row = mysqli_fetch_assoc($query)) {
              $i++;
        ?>
        <tr>
          <th scope="row"><?php echo $i; ?></th>
          <td><?php echo htmlspecialchars($row['f_name']); ?></td>
          <td><?php echo htmlspecialchars($row['l_name']); ?></td>
          <td><?php echo htmlspecialchars($row['gender']); ?></td>
          <td>
            <?php if (!empty($row['image_path'])) { ?>
              <img class="img-thumbnail" width="100" src="<?php echo htmlspecialchars($row['image_path']); ?>" alt="Image">
            <?php } else { 
              echo "No Image"; 
            } ?>
          </td>
          <td>
            <?php if (!empty($row['music_path'])) { ?>
              <audio controls>
                <source src="<?php echo htmlspecialchars($row['music_path']); ?>" type="audio/mp3">
                Your browser does not support the audio element.
              </audio>
            <?php } else { 
              echo "No Music"; 
            } ?>
          </td>
        </tr>
        <?php
          }
        ?>
      </tbody>
    </table>
  </div>
</body>
</html>
