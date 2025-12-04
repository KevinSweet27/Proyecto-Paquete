import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:geolocator/geolocator.dart';
import 'package:http/http.dart' as http;
import 'dart:convert';
import 'dart:io';
import 'main.dart';
import 'package:shared_preferences/shared_preferences.dart';

class HomePage extends StatefulWidget {
  const HomePage({super.key});

  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  List paquetes = [];
  int? paqueteSeleccionado;
  XFile? imagen;
  Position? posicion;

  @override
  void initState() {
    super.initState();
    cargarPaquetes();
  }

  Future<void> cargarPaquetes() async {
    SharedPreferences prefs = await SharedPreferences.getInstance();
    String? token = prefs.getString("token");

    final url = Uri.parse("$API_BASE/paquetes");

    final response = await http.get(
      url,
      headers: {"Authorization": "Bearer $token"},
    );

    if (response.statusCode == 200) {
      setState(() {
        paquetes = json.decode(response.body);
      });
    } else {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text("Error al cargar paquetes: ${response.body}")),
      );
    }
  }

  Future<void> tomarFoto() async {
    final picker = ImagePicker();
    imagen = await picker.pickImage(source: ImageSource.camera);
    setState(() {});
  }

  Future<void> obtenerGPS() async {
    bool servicios = await Geolocator.isLocationServiceEnabled();
    if (!servicios) return;

    LocationPermission permiso = await Geolocator.requestPermission();
    if (permiso == LocationPermission.denied) return;

    posicion = await Geolocator.getCurrentPosition();
    setState(() {});
  }

  Future<void> enviarEntrega() async {
    if (paqueteSeleccionado == null || imagen == null || posicion == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text("Faltan datos")),
      );
      return;
    }

    SharedPreferences prefs = await SharedPreferences.getInstance();
    String? token = prefs.getString("token");

    final bytes = await File(imagen!.path).readAsBytes();
    final img64 = base64Encode(bytes);

    final url = Uri.parse("$API_BASE/deliver");

    final response = await http.post(
      url,
      headers: {
        "Authorization": "Bearer $token",
        "Content-Type": "application/json",
      },
      body: jsonEncode({
        "package_id": paqueteSeleccionado,
        "latitude": posicion!.latitude,
        "longitude": posicion!.longitude,
        "image_base64": img64,
      }),
    );

    if (response.statusCode == 200) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text("Paquete entregado")),
      );

      imagen = null;
      posicion = null;
      paqueteSeleccionado = null;

      cargarPaquetes();
      setState(() {});
    } else {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text("Error al enviar: ${response.body}")),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text("Entregas")),
      body: Padding(
        padding: const EdgeInsets.all(20),
        child: ListView(
          children: [
            const Text("Selecciona un paquete:"),
            DropdownButton<int>(
              isExpanded: true,
              value: paqueteSeleccionado,
              hint: const Text("Paquetes"),
              items: paquetes.map<DropdownMenuItem<int>>((p) {
                return DropdownMenuItem<int>(
                  value: p["id"] as int,
                  child: Text("${p["id"]} - ${p["direccion_dest"]}"),
                );
              }).toList(),
              onChanged: (v) {
                setState(() => paqueteSeleccionado = v);
              },
            ),

            const SizedBox(height: 20),
            ElevatedButton(onPressed: tomarFoto, child: const Text("Tomar foto")),
            imagen != null ? Image.file(File(imagen!.path), height: 180) : Container(),

            const SizedBox(height: 20),
            ElevatedButton(onPressed: obtenerGPS, child: const Text("Obtener GPS")),
            posicion != null
                ? Text("Lat: ${posicion!.latitude}, Lng: ${posicion!.longitude}")
                : Container(),

            const SizedBox(height: 30),
            ElevatedButton(
              onPressed: enviarEntrega,
              child: const Text("Paquete entregado"),
            ),
          ],
        ),
      ),
    );
  }
}
