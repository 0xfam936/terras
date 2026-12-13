import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const MODEL_FILES = {
  terrace: "terras.glb",
  backpoles: "backpoles.glb",
  front_pole_mid: "frontpole.glb",
  terrace_top: "top_panes.glb",
  top_side_pane: "top_side_pane.glb",
  left_pane: "left_panel.glb",
  right_pane: "right_panel.glb",
  front_panel_left: "front_panel_left.glb",
  front_panel_right: "front_panel_right.glb",
  front_pane_no_pole: "front_pane_no_pole.glb",
};

const CORE_KEYS = ["terrace", "terrace_top", "top_side_pane"];
const TOGGLE_KEYS = [
  "backpoles",
  "left_pane",
  "right_pane",
  "front_panel_left",
  "front_panel_right",
  "front_pane_no_pole",
];

const BASE_WIDTH = 306;
const BASE_HEIGHT = 200;
const BASE_DEPTH = 206;
const BASE_SCALE = 1.2;

// The terrace is centred on the scene origin; the ground and patio follow it.
const SCENE_CENTER_X = 0;
const SCENE_CENTER_Z = 0;

// Hard dimension limits in centimetres. Keep these in sync with app.py/app.js.
const DIMENSION_LIMITS = {
  width: { min: 100, max: 600 },
  height: { min: 100, max: 300 },
  depth: { min: 100, max: 400 },
};

const FRAME_KEYS = new Set(["terrace", "backpoles", "front_pole_mid"]);

function number(value, fallback) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
}

function isGlass(material) {
  const text = `${material?.name || ""} ${material?.description || ""}`.toLowerCase();
  return text.includes("glas") || text.includes("glass");
}

function isPanel(material) {
  const text = `${material?.name || ""} ${material?.description || ""}`.toLowerCase();
  return (
    material?.kind === "frame_solid" ||
    text.includes("pan") ||
    text.includes("solid")
  );
}

function isPolycarbonate(material) {
  const text = `${material?.name || ""} ${material?.description || ""}`.toLowerCase();
  return text.includes("polycarbonaat");
}

export class TerraceViewer {
  constructor(container, options = {}) {
    this.container = container;
    this.modelsBase = options.modelsBase || "/assets/models/";
    this.onReady = options.onReady || (() => {});
    this.onError = options.onError || (() => {});

    this.groups = {};
    this.meshes = {};
    this.state = null;
    this.frame = null;
    this.localBox = null;
    this.patio = null;

    this._initScene();
    this._buildContext();
    this._observeSize();
  }

  _initScene() {
    const width = Math.max(1, this.container.clientWidth);
    const height = Math.max(1, this.container.clientHeight);

    this.scene = new THREE.Scene();

    // Vertical blue-sky gradient used as the scene background.
    const skyCanvas = document.createElement("canvas");
    skyCanvas.width = 2;
    skyCanvas.height = 512;
    const skyContext = skyCanvas.getContext("2d");
    const skyGradient = skyContext.createLinearGradient(0, 0, 0, 512);
    skyGradient.addColorStop(0, "#2f86d6");
    skyGradient.addColorStop(0.55, "#7ec3f0");
    skyGradient.addColorStop(1, "#d8efff");
    skyContext.fillStyle = skyGradient;
    skyContext.fillRect(0, 0, 2, 512);
    const skyTexture = new THREE.CanvasTexture(skyCanvas);
    skyTexture.colorSpace = THREE.SRGBColorSpace;
    this.scene.background = skyTexture;
    this.scene.fog = new THREE.Fog("#cfe9fb", 55, 150);

    this.camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 500);
    this.camera.position.set(8, 10, 22);

    this.renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: false,
      preserveDrawingBuffer: true,
      powerPreference: "high-performance",
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setSize(width, height, false);
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    this.renderer.domElement.setAttribute("aria-label", "3D terras voorbeeld");
    this.container.appendChild(this.renderer.domElement);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.075;
    this.controls.minDistance = 3;
    this.controls.maxDistance = 90;
    this.controls.maxPolarAngle = Math.PI / 2 - 0.02;
    this.controls.target.set(-6, 2, 8);
    this.controls.update();

    const hemisphere = new THREE.HemisphereLight("#d8efff", "#25301f", 1.15);
    this.scene.add(hemisphere);

    const sun = new THREE.DirectionalLight("#fff2d8", 2.35);
    sun.position.set(12, 20, 14);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.camera.near = 1;
    sun.shadow.camera.far = 70;
    sun.shadow.camera.left = -28;
    sun.shadow.camera.right = 28;
    sun.shadow.camera.top = 28;
    sun.shadow.camera.bottom = -28;
    sun.shadow.bias = -0.0004;
    this.scene.add(sun);

    const fill = new THREE.DirectionalLight("#9ec8ff", 0.55);
    fill.position.set(-16, 10, -12);
    this.scene.add(fill);

    this.group = new THREE.Group();
    this.group.rotation.y = Math.PI / 2;
    this.scene.add(this.group);

    this.renderer.setAnimationLoop((time) => this._render(time));
  }

  _buildContext() {
    const groundGeometry = new THREE.PlaneGeometry(180, 180);
    const groundMaterial = new THREE.MeshStandardMaterial({
      color: "#16251a",
      roughness: 1,
      metalness: 0,
    });
    const ground = new THREE.Mesh(groundGeometry, groundMaterial);
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = -0.05;
    ground.receiveShadow = true;
    this.scene.add(ground);

    this.patio = new THREE.Mesh(
      new THREE.BoxGeometry(1, 0.16, 1),
      new THREE.MeshStandardMaterial({ color: "#716f66", roughness: 0.92 })
    );
    this.patio.position.y = -0.08;
    this.patio.receiveShadow = true;
    this.scene.add(this.patio);
  }

  _observeSize() {
    this.resizeObserver = new ResizeObserver(() => this._resize());
    this.resizeObserver.observe(this.container);
    window.addEventListener("resize", () => this._resize());
  }

  _resize() {
    const width = Math.max(1, this.container.clientWidth);
    const height = Math.max(1, this.container.clientHeight);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(width, height, false);
  }

  _render() {
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
  }

  _limit(name, value) {
    const { min, max } = DIMENSION_LIMITS[name];
    return Math.min(max, Math.max(min, number(value, min)));
  }

  _measure() {
    if (!this.groups.terrace) return;

    const position = this.group.position.clone();
    const rotation = this.group.rotation.clone();
    const scale = this.group.scale.clone();

    this.group.position.set(0, 0, 0);
    this.group.rotation.set(0, 0, 0);
    this.group.scale.set(1, 1, 1);
    this.group.updateMatrixWorld(true);
    this.localBox = new THREE.Box3().setFromObject(this.group);

    this.group.position.copy(position);
    this.group.rotation.copy(rotation);
    this.group.scale.copy(scale);
    this.group.updateMatrixWorld(true);
  }

  _placeGroup(scaleX, scaleY, scaleZ) {
    if (!this.localBox) return;

    const box = this.localBox;
    this.group.scale.set(scaleX, scaleY, scaleZ);

    // Keep the bottom edge exactly on the ground. The local model has its
    // floor at y = 0, so scaling never lifts the terrace.
    const y = -box.min.y * scaleY;

    // The group is rotated 90 degrees: local z becomes world x and local x
    // becomes world z. Centre the footprint on the scene origin.
    const localXCenter = (box.min.x + box.max.x) / 2;
    const localZCenter = (box.min.z + box.max.z) / 2;
    const x = SCENE_CENTER_X - localZCenter * scaleZ;
    const z = SCENE_CENTER_Z + localXCenter * scaleX;

    this.group.position.set(x, y, z);
    this.group.updateMatrixWorld(true);

    this._placePatio();
  }

  _placePatio() {
    if (!this.patio || !this.localBox) return;

    const box = this.localBox;
    const depthExtent = (box.max.z - box.min.z) * this.group.scale.z;
    const widthExtent = (box.max.x - box.min.x) * this.group.scale.x;
    const centerX =
      this.group.position.x +
      ((box.min.z + box.max.z) / 2) * this.group.scale.z;
    const centerZ =
      this.group.position.z -
      ((box.min.x + box.max.x) / 2) * this.group.scale.x;

    // Patio follows the terrace footprint, with a small border on every side.
    this.patio.scale.set(depthExtent + 0.8, 1, widthExtent + 0.8);
    this.patio.position.set(centerX, -0.08, centerZ);
  }

  async load() {
    const loader = new GLTFLoader();
    const entries = Object.entries(MODEL_FILES);

    const results = await Promise.allSettled(
      entries.map(async ([key, filename]) => {
        const gltf = await loader.loadAsync(`${this.modelsBase}${filename}`);
        const object = gltf.scene;
        object.name = key;
        this.group.add(object);
        this.groups[key] = object;
        this.meshes[key] = [];
        object.traverse((child) => {
          if (child.isMesh) {
            child.castShadow = true;
            child.receiveShadow = true;
            child.frustumCulled = false;
            this.meshes[key].push(child);
          }
        });
      })
    );

    const failures = results.filter((result) => result.status === "rejected");
    if (failures.length) {
      console.warn(
        "Some terrace models could not be loaded:",
        failures.map((failure) => failure.reason?.message || failure.reason)
      );
    }
    if (results.every((result) => result.status === "rejected")) {
      throw new Error("No 3D models could be loaded.");
    }

    this._measure();
    if (this.state) this.setState(this.state);
    this.resetCamera();
    this.onReady();
  }

  _materialFor(key, material) {
    const color = new THREE.Color(material?.hex || "#383E42");
    const glass = isGlass(material);
    const panel = isPanel(material);
    const poly = isPolycarbonate(material);

    if (!FRAME_KEYS.has(key) && (glass || poly) && !panel) {
      return new THREE.MeshPhysicalMaterial({
        color,
        transparent: true,
        opacity: glass ? 0.34 : 0.68,
        roughness: glass ? 0.06 : 0.34,
        metalness: 0,
        transmission: 0,
        side: THREE.DoubleSide,
        depthWrite: false,
        clearcoat: glass ? 0.65 : 0.1,
        clearcoatRoughness: 0.08,
      });
    }

    if (!FRAME_KEYS.has(key) && panel) {
      return new THREE.MeshStandardMaterial({
        color,
        roughness: 0.55,
        metalness: 0.05,
        side: THREE.DoubleSide,
      });
    }

    return new THREE.MeshStandardMaterial({
      color,
      roughness: 0.46,
      metalness: 0.55,
      side: THREE.DoubleSide,
    });
  }

  _applyMaterial(key, material) {
    const meshes = this.meshes[key] || [];
    if (!meshes.length) return;

    const nextMaterial = this._materialFor(key, material);
    const oldMaterials = new Set();

    for (const mesh of meshes) {
      if (mesh.material) oldMaterials.add(mesh.material);
      mesh.material = nextMaterial;
      mesh.castShadow = !nextMaterial.transparent || nextMaterial.opacity > 0.7;
      mesh.receiveShadow = true;
    }

    for (const materialToDispose of oldMaterials) {
      if (materialToDispose !== nextMaterial) materialToDispose.dispose?.();
    }
  }

  setState(state) {
    this.state = state;
    if (!this.groups.terrace) return;

    const dimensions = state?.dimensions || {};
    const width = this._limit("width", dimensions.width ?? BASE_WIDTH);
    const height = this._limit("height", dimensions.height ?? BASE_HEIGHT);
    const depth = this._limit("depth", dimensions.depth ?? BASE_DEPTH);

    const scaleX = (width / BASE_WIDTH) * BASE_SCALE;
    const scaleY = (height / BASE_HEIGHT) * BASE_SCALE;
    const scaleZ = (depth / BASE_DEPTH) * BASE_SCALE;

    this._placeGroup(scaleX, scaleY, scaleZ);

    const elements = state?.elements || {};
    const visibility = {};
    for (const key of CORE_KEYS) visibility[key] = true;
    for (const key of TOGGLE_KEYS) visibility[key] = Boolean(elements[key]);
    visibility.front_pole_mid = width >= 400;

    for (const [key, object] of Object.entries(this.groups)) {
      object.visible = Boolean(visibility[key]);
    }

    const materials = state?.materials || {};
    for (const key of Object.keys(MODEL_FILES)) {
      if (materials[key]) this._applyMaterial(key, materials[key]);
    }
  }

  resetCamera() {
    if (!this.group) return;
    this.group.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(this.group);
    if (box.isEmpty()) return;

    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3());
    const distance = Math.max(6, size.length() * 1.15);

    this.controls.target.copy(center);
    this.camera.position.copy(
      center.clone().add(new THREE.Vector3(0.9, 0.32, 1.15).normalize().multiplyScalar(distance))
    );
    this.camera.near = Math.max(0.05, distance / 1000);
    this.camera.far = Math.max(100, distance * 20);
    this.camera.updateProjectionMatrix();
    this.controls.update();
  }

  capture() {
    this.renderer.render(this.scene, this.camera);
    return this.renderer.domElement.toDataURL("image/png");
  }

  dispose() {
    this.resizeObserver?.disconnect();
    this.renderer.setAnimationLoop(null);
    this.renderer.dispose();
    this.container.innerHTML = "";
  }
}
