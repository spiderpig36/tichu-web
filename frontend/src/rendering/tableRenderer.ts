import * as THREE from "three/webgpu";

import { GameState } from "../types";

/**
 * Render a 3D table and current player hand using WebGPU.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export class TableRenderer {
  private readonly container: HTMLElement;
  private readonly scene: THREE.Scene;
  private readonly camera: THREE.PerspectiveCamera;
  private readonly renderer: THREE.WebGPURenderer;
  private readonly cardGroup: THREE.Group;
  private readonly raycaster: THREE.Raycaster;
  private readonly pointer: THREE.Vector2;
  private readonly cardMeshes: Map<number, THREE.Mesh> = new Map();
  private selectedIndices: Set<number> = new Set();
  private onCardToggle: ((index: number) => void) | null = null;

  /**
   * Create the renderer and scene graph.
   *
   * Parameters:
   *     container: Renderer host element.
   * Returns:
   *     None.
   * Exceptions raised:
   *     Error: If browser does not support WebGPU.
   */
  constructor(container: HTMLElement) {
    if (!("gpu" in navigator)) {
      throw new Error("WebGPU is not available in this browser.");
    }
    this.container = container;
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color("#0c1716");
    this.camera = new THREE.PerspectiveCamera(50, 1, 0.1, 100);
    this.camera.position.set(0, 3.4, 8.2);
    this.camera.lookAt(0, 0, 0);
    this.renderer = new THREE.WebGPURenderer({ antialias: true, alpha: false });
    this.cardGroup = new THREE.Group();
    this.raycaster = new THREE.Raycaster();
    this.pointer = new THREE.Vector2();
    this.scene.add(this.cardGroup);
    this.createStaticScene();
    this.container.appendChild(this.renderer.domElement);
    this.renderer.domElement.addEventListener("pointerdown", (event) => this.handlePointerDown(event));
    this.resize();
    window.addEventListener("resize", () => this.resize());
    this.renderScene();
  }

  /**
   * Construct table geometry and lights.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private createStaticScene(): void {
    const ambient = new THREE.AmbientLight(0xffffff, 0.7);
    const key = new THREE.DirectionalLight(0xfff2de, 0.8);
    key.position.set(5, 8, 6);
    const fill = new THREE.DirectionalLight(0xf6f0e4, 0.5);
    fill.position.set(-5, 4, -3);
    const tableRadius = 3.1;
    const table = new THREE.Mesh(
      new THREE.CylinderGeometry(tableRadius, tableRadius, 0.3, 64),
      new THREE.MeshStandardMaterial({ color: 0x6f4a2f, metalness: 0.1, roughness: 0.82 })
    );
    table.position.y = -0.35;
    const legMaterial = new THREE.MeshStandardMaterial({ color: 0x5b3b24, metalness: 0.08, roughness: 0.86 });
    const legOffset = 1.55;
    const legY = -1.35;
    const legs = [
      new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.19, 2.0, 24), legMaterial),
      new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.19, 2.0, 24), legMaterial),
      new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.19, 2.0, 24), legMaterial),
      new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.19, 2.0, 24), legMaterial)
    ];
    legs[0].position.set(legOffset, legY, legOffset);
    legs[1].position.set(-legOffset, legY, legOffset);
    legs[2].position.set(legOffset, legY, -legOffset);
    legs[3].position.set(-legOffset, legY, -legOffset);
    this.scene.add(ambient, key, fill, table, ...legs);
  }

  /**
   * Update dynamic objects from current game state.
   *
   * Parameters:
   *     state: Current authenticated game state.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  update(
    state: GameState,
    selectedIndices: Set<number>,
    onCardToggle: (index: number) => void
  ): void {
    this.cardGroup.clear();
    this.cardMeshes.clear();
    this.selectedIndices = new Set(selectedIndices);
    this.onCardToggle = onCardToggle;
    const ownPlayer = state.players.find((player) => player.player_idx === state.player_idx);
    const hand = ownPlayer?.hand ?? [];
    const cardHeight = 1.2;
    const cardWidth = (cardHeight * 56) / 87;
    const spacing = 0.66;
    const rowY = -1.55;
    const rowZ = 2.6;
    hand.forEach((card, index) => {
      const isSelected = this.selectedIndices.has(index);
      const mesh = this.createCardMesh(card.value, cardWidth, cardHeight, isSelected);
      const offset = index - (hand.length - 1) / 2;
      mesh.position.set(offset * spacing, rowY + (isSelected ? 0.26 : 0), rowZ);
      mesh.userData = { cardIndex: index };
      this.cardMeshes.set(index, mesh);
      this.cardGroup.add(mesh);
    });
    const tableCardHeight = 1.0;
    const tableCardWidth = (tableCardHeight * 56) / 87;
    const tableSpacing = 0.62;
    state.current_play_cards.forEach((card, index) => {
      const mesh = this.createCardMesh(card.value, tableCardWidth, tableCardHeight, false);
      const offset = index - (state.current_play_cards.length - 1) / 2;
      mesh.position.set(offset * tableSpacing, -0.02, 0.15);
      this.cardGroup.add(mesh);
    });
    this.renderScene();
  }

  /**
   * Create one card mesh with generated card-face texture.
   *
   * Parameters:
   *     label: Card label text.
   *     color: Card color identifier.
   * Returns:
   *     THREE.Mesh: Card mesh.
   * Exceptions raised:
   *     None.
   */
  private createCardMesh(value: number, cardWidth: number, cardHeight: number, isSelected: boolean): THREE.Mesh {
    const texture = this.createCardTexture(value, isSelected);
    const material = new THREE.MeshStandardMaterial({
      map: texture,
      transparent: true,
      alphaTest: 0.2,
      metalness: 0.02,
      roughness: 0.8
    });
    return new THREE.Mesh(new THREE.PlaneGeometry(cardWidth, cardHeight), material);
  }

  /**
   * Create card-face texture canvas.
   *
   * Parameters:
   *     label: Card label text.
   *     color: Card color identifier.
   * Returns:
   *     THREE.CanvasTexture: Texture object.
   * Exceptions raised:
   *     None.
   */
  private createCardTexture(value: number, isSelected: boolean): THREE.CanvasTexture {
    const canvas = document.createElement("canvas");
    canvas.width = 360;
    canvas.height = 512;
    const ctx = canvas.getContext("2d");
    if (ctx === null) {
      return new THREE.CanvasTexture(canvas);
    }
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const radius = 32;
    const width = canvas.width - 24;
    const height = canvas.height - 24;
    const x = 12;
    const y = 12;
    ctx.beginPath();
    ctx.moveTo(x + radius, y);
    ctx.lineTo(x + width - radius, y);
    ctx.quadraticCurveTo(x + width, y, x + width, y + radius);
    ctx.lineTo(x + width, y + height - radius);
    ctx.quadraticCurveTo(x + width, y + height, x + width - radius, y + height);
    ctx.lineTo(x + radius, y + height);
    ctx.quadraticCurveTo(x, y + height, x, y + height - radius);
    ctx.lineTo(x, y + radius);
    ctx.quadraticCurveTo(x, y, x + radius, y);
    ctx.closePath();
    ctx.fillStyle = "#ffffff";
    ctx.fill();
    ctx.strokeStyle = isSelected ? "#f0c400" : "#d7d7d7";
    ctx.lineWidth = isSelected ? 8 : 4;
    ctx.stroke();
    ctx.fillStyle = "#111111";
    ctx.font = "bold 110px Space Grotesk";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(String(value), canvas.width / 2, canvas.height / 2);
    const texture = new THREE.CanvasTexture(canvas);
    texture.needsUpdate = true;
    return texture;
  }

  /**
   * Handle pointer selection on rendered card meshes.
   *
   * Parameters:
   *     event: Pointer event from renderer canvas.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private handlePointerDown(event: PointerEvent): void {
    if (this.onCardToggle === null || this.cardMeshes.size === 0) {
      return;
    }
    const rect = this.renderer.domElement.getBoundingClientRect();
    this.pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    this.pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    this.raycaster.setFromCamera(this.pointer, this.camera);
    const intersections = this.raycaster.intersectObjects(Array.from(this.cardMeshes.values()), false);
    if (intersections.length === 0) {
      return;
    }
    const hit = intersections[0].object as THREE.Mesh;
    const cardIndex = hit.userData.cardIndex;
    if (typeof cardIndex !== "number") {
      return;
    }
    this.onCardToggle(cardIndex);
  }

  /**
   * Render the scene once.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private renderScene(): void {
    this.renderer.render(this.scene, this.camera);
  }

  /**
   * Resize renderer to host container.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private resize(): void {
    const width = this.container.clientWidth;
    const height = this.container.clientHeight;
    this.camera.aspect = Math.max(width / Math.max(height, 1), 0.5);
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(width, height);
    this.renderScene();
  }

  /**
   * Dispose renderer resources.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  dispose(): void {
    this.renderer.dispose();
  }
}
